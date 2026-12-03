import pytest

from codedrift.updates.github_app_auth import (
    GitHubAppAuth,
    GitHubAPIError,
)
from codedrift.updates.manifest_editor import UpdateError


REPOSITORY = "https://github.com/example/demo.git"


@pytest.fixture
def auth(monkeypatch):

    instance = GitHubAppAuth()

    monkeypatch.setattr(
        instance, "is_configured", lambda: True
    )

    monkeypatch.setattr(
        instance, "generate_jwt", lambda: "mock-jwt"
    )

    return instance


def installation():

    return {
        "id": 12345,
        "suspended_at": None,
        "permissions": {
            "contents": "write",
            "pull_requests": "write",
        },
    }


def test_repository_name(auth):

    assert auth.repository_name(REPOSITORY) == "example/demo"


def test_not_configured(monkeypatch):

    auth = GitHubAppAuth()

    monkeypatch.setattr(
        auth, "is_configured", lambda: False
    )

    result = auth.get_repository_access(REPOSITORY)

    assert result["authorized"] is False
    assert result["status"] == "not_configured"


def test_authorized_repository(auth, monkeypatch):

    monkeypatch.setattr(
        auth,
        "get_installation",
        lambda url: installation(),
    )

    result = auth.get_repository_access(REPOSITORY)

    assert result["authorized"] is True
    assert result["mode"] == "read_write"
    assert result["installation_id"] == 12345


def test_uninstalled_repository(auth, monkeypatch):

    monkeypatch.setattr(
        auth,
        "get_installation",
        lambda url: None,
    )

    result = auth.get_repository_access(REPOSITORY)

    assert result["authorized"] is False
    assert result["mode"] == "read_only"
    assert result["status"] == "not_installed"


def test_insufficient_permissions(auth, monkeypatch):

    data = installation()
    data["permissions"]["contents"] = "read"

    monkeypatch.setattr(
        auth,
        "get_installation",
        lambda url: data,
    )

    result = auth.get_repository_access(REPOSITORY)

    assert result["authorized"] is False
    assert result["status"] == "insufficient_permissions"


def test_suspended_installation(auth, monkeypatch):

    data = installation()
    data["suspended_at"] = "2026-12-02"

    monkeypatch.setattr(
        auth,
        "get_installation",
        lambda url: data,
    )

    assert auth.get_repository_access(
        REPOSITORY
    )["authorized"] is False


def test_repository_not_found(auth, monkeypatch):

    def fake_request(*args, **kwargs):
        raise GitHubAPIError(404)

    monkeypatch.setattr(auth, "request", fake_request)

    assert auth.get_installation(REPOSITORY) is None


def test_authentication_failure(auth, monkeypatch):

    def fake_request(*args, **kwargs):
        raise GitHubAPIError(401)

    monkeypatch.setattr(auth, "request", fake_request)

    result = auth.get_repository_access(REPOSITORY)

    assert result["authorized"] is False
    assert result["status"] == "authorization_error"


def test_installation_token(auth, monkeypatch):

    monkeypatch.setattr(
        auth,
        "get_installation",
        lambda url: installation(),
    )

    def fake_request(method, path, token, data=None):

        assert method == "POST"
        assert path == "/app/installations/12345/access_tokens"
        assert token == "mock-jwt"
        assert data["repositories"] == ["demo"]
        assert data["permissions"]["contents"] == "write"
        assert data["permissions"]["pull_requests"] == "write"

        return {"token": "mock-installation-token"}

    monkeypatch.setattr(auth, "request", fake_request)

    assert auth.get_installation_token(
        REPOSITORY
    ) == "mock-installation-token"


def test_reject_unauthorized_token(auth, monkeypatch):

    monkeypatch.setattr(
        auth,
        "get_installation",
        lambda url: None,
    )

    with pytest.raises(UpdateError):
        auth.get_installation_token(REPOSITORY)


def test_reject_missing_token(auth, monkeypatch):

    monkeypatch.setattr(
        auth,
        "get_installation",
        lambda url: installation(),
    )

    monkeypatch.setattr(
        auth,
        "request",
        lambda *args, **kwargs: {},
    )

    with pytest.raises(UpdateError):
        auth.get_installation_token(REPOSITORY)


def test_writer_uses_installation_token(monkeypatch):

    from codedrift.updates.github_writer import GitHubWriter

    monkeypatch.setattr(
        GitHubAppAuth,
        "get_installation_token",
        lambda self, url: "mock-installation-token",
    )

    writer = GitHubWriter(REPOSITORY)

    assert writer.token == "mock-installation-token"
    assert writer.repository == "example/demo"
