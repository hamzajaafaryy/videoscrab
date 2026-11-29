from fastapi.testclient import TestClient

from main import app


client = TestClient(app)


def test_processing_endpoints_fail_closed_without_server_token(monkeypatch):
    monkeypatch.delenv("VIDEO_API_TOKEN", raising=False)
    response = client.post("/api/analyze", json={"url": "https://video.example/watch"})
    assert response.status_code == 503


def test_processing_endpoints_reject_invalid_bearer_token(monkeypatch):
    monkeypatch.setenv("VIDEO_API_TOKEN", "server-secret")
    response = client.post(
        "/api/analyze",
        headers={"Authorization": "Bearer wrong-secret"},
        json={"url": "https://video.example/watch"},
    )
    assert response.status_code == 401


def test_processing_endpoints_accept_configured_bearer_token(monkeypatch):
    monkeypatch.setenv("VIDEO_API_TOKEN", "server-secret")
    response = client.post(
        "/api/analyze",
        headers={"Authorization": "Bearer server-secret"},
        json={},
    )
    # Authentication passed; request-body validation is now responsible.
    assert response.status_code == 422
