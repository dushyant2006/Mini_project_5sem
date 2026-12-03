import json

from unittest.mock import patch, MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from codedrift.api.gemini_service import (
    generate_remediation,
    GeminiError,
)
from codedrift.api.v2_server import create_app


def test_gemini_missing_key(monkeypatch):

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(GeminiError):
        generate_remediation({"name": "Flask"})


def test_gemini_generation(monkeypatch):

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    response = MagicMock()

    response.read.return_value = json.dumps({
        "candidates": [{
            "content": {
                "parts": [{"text": "Review removed APIs."}]
            },
            "finishReason": "STOP",
        }]
    }).encode()

    with patch(
        "codedrift.api.gemini_service.urlopen"
    ) as mocked:

        mocked.return_value.__enter__.return_value = response

        result = generate_remediation({
            "name": "Flask",
            "baseline_version": "2.2.5",
            "latest_release": "2.3.3",
        })

    assert result["package"] == "Flask"
    assert result["guidance"] == "Review removed APIs."
    assert result["ai_generated"] is True


def test_ai_requires_admin(tmp_path, monkeypatch):

    monkeypatch.setenv("CODEDRIFT_ADMIN_TOKEN", "a" * 32)

    app = create_app(tmp_path)
    client = TestClient(app)

    response = client.post(
        f"/api/v2/scans/{uuid4()}/ai-remediation/0"
    )

    assert response.status_code == 403


def test_ai_endpoint(tmp_path, monkeypatch):

    monkeypatch.setenv("CODEDRIFT_ADMIN_TOKEN", "a" * 32)

    app = create_app(tmp_path)
    client = TestClient(app)
    scan_id = uuid4()

    monkeypatch.setattr(
        app.state.scan_store,
        "get",
        lambda scan_id: {
            "status": "completed",
            "report": {
                "dependencies": [{"name": "Flask"}]
            },
        },
    )

    with patch(
        "codedrift.api.gemini_service.generate_remediation",
        return_value={
            "package": "Flask",
            "guidance": "Test guidance",
        },
    ):

        response = client.post(
            f"/api/v2/scans/{scan_id}/ai-remediation/0",
            headers={"X-CodeDrift-Admin": "a" * 32},
        )

    assert response.status_code == 200
    assert response.json()["guidance"] == "Test guidance"


def test_ai_invalid_dependency(tmp_path, monkeypatch):

    monkeypatch.setenv("CODEDRIFT_ADMIN_TOKEN", "a" * 32)

    app = create_app(tmp_path)
    client = TestClient(app)

    monkeypatch.setattr(
        app.state.scan_store,
        "get",
        lambda scan_id: {
            "status": "completed",
            "report": {"dependencies": []},
        },
    )

    response = client.post(
        f"/api/v2/scans/{uuid4()}/ai-remediation/0",
        headers={"X-CodeDrift-Admin": "a" * 32},
    )

    assert response.status_code == 404
