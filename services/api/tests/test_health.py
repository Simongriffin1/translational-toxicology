from __future__ import annotations

from fastapi.testclient import TestClient


def test_live(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "X-Request-ID" in response.headers


def test_ready(client: TestClient) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "up"


def test_version(client: TestClient) -> None:
    response = client.get("/version")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "hss-api"
    assert body["version"] == "0.1.0-test"
    assert body["git_sha"] == "testsha"
    assert body["app_env"] == "test"


def test_request_id_echo(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "fixed-id-123"})
    assert response.headers["X-Request-ID"] == "fixed-id-123"
