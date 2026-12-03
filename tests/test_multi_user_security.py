import pytest

from fastapi.testclient import TestClient

from codedrift.api.v2_server import create_app
from codedrift.api.github_oauth import (
    sessions,
    SESSION_COOKIE,
    ORIGIN,
)
import time


@pytest.fixture
def client(tmp_path, monkeypatch):

    monkeypatch.setenv("CODEDRIFT_MULTI_USER", "1")

    app = create_app(tmp_path)

    sessions.clear()

    with TestClient(app, base_url=ORIGIN) as client:
        yield client

    sessions.clear()


def login(client, user_id):

    session_id = f"test-session-{user_id}"

    sessions[session_id] = {
        "user": {
            "id": user_id,
            "login": f"user{user_id}",
        },
        "access_token": "mock-token",
        "expires_at": time.time() + 3600,
    }

    client.cookies.set(SESSION_COOKIE, session_id)


def create_scan(client, owner_id):

    return client.app.state.scan_store.create(
        repository_url="https://github.com/example/demo.git",
        offline=False,
        max_comparisons=5,
        owner_id=owner_id,
    )


def test_anonymous_history_blocked(client):

    response = client.get("/api/v2/scans")

    assert response.status_code == 401


def test_anonymous_scan_blocked(client):

    response = client.post(
        "/api/v2/analyze",
        json={
            "repository_url": "https://github.com/example/demo"
        },
    )

    assert response.status_code == 401


def test_user_can_view_own_scan(client):

    login(client, 101)

    scan = create_scan(client, 101)

    response = client.get(
        f"/api/v2/scans/{scan['id']}"
    )

    assert response.status_code == 200


def test_cross_user_scan_blocked(client):

    login(client, 101)

    scan = create_scan(client, 202)

    response = client.get(
        f"/api/v2/scans/{scan['id']}"
    )

    assert response.status_code == 404


def test_history_isolation(client):

    login(client, 101)

    own = create_scan(client, 101)
    create_scan(client, 202)
    create_scan(client, None)

    response = client.get("/api/v2/scans")

    assert response.status_code == 200

    records = response.json()["scans"]

    assert len(records) == 1
    assert records[0]["id"] == own["id"]


def test_invalid_origin_blocked(client):

    login(client, 101)

    response = client.post(
        "/api/v2/analyze",
        headers={"Origin": "https://untrusted.example"},
        json={
            "repository_url": "https://github.com/example/demo"
        },
    )

    assert response.status_code == 403


def test_cross_user_pr_blocked(client):

    login(client, 101)

    scan = create_scan(client, 202)

    response = client.post(
        f"/api/v2/scans/{scan['id']}/updates/approve",
        headers={"Origin": ORIGIN},
        json={"update_ids": [0]},
    )

    assert response.status_code == 404


def test_session_identity(client):

    login(client, 101)

    response = client.get("/api/v2/auth/me")

    data = response.json()

    assert response.status_code == 200
    assert data["authenticated"] is True
    assert data["multi_user"] is True
    assert data["user"]["id"] == 101
    assert "access_token" not in response.text


def test_logout(client):

    login(client, 101)

    response = client.post(
        "/api/v2/auth/logout",
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 200

    response = client.get("/api/v2/scans")

    assert response.status_code == 401


def test_expired_session(client):

    login(client, 101)

    sessions["test-session-101"]["expires_at"] = 0

    response = client.get("/api/v2/scans")

    assert response.status_code == 401
