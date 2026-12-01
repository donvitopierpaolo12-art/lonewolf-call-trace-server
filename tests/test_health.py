"""Tests for health and root endpoints."""

from fastapi.testclient import TestClient

from app import __version__
from app.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "LONEWOLF CALL TRACE"
    assert body["version"] == __version__


def test_root_returns_service_description() -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "LONEWOLF CALL TRACE"
    assert body["health"] == "/health"


def test_responses_are_json() -> None:
    for path in ("/", "/health"):
        response = client.get(path)
        assert "application/json" in response.headers["content-type"]


def test_app_starts() -> None:
    # The application object is importable and exposes its routes.
    assert app.title == "LONEWOLF CALL TRACE"
    assert app.version == __version__
