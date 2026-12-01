"""Tests for health and root endpoints."""

from fastapi.testclient import TestClient

from app import __version__
from app.main import app, create_app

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



def test_production_does_not_create_sqlite_tables_or_expose_docs(tmp_path, monkeypatch) -> None:
    from app.core.config import get_settings

    database_path = tmp_path / "production.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database_path}")
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("CREATE_TABLES_ON_STARTUP", "true")
    get_settings.cache_clear()
    try:
        production_app = create_app()
        assert not database_path.exists()

        with TestClient(production_app) as production_client:
            response = production_client.get("/")

        assert response.status_code == 200
        assert response.json()["docs"] is None
    finally:
        get_settings.cache_clear()
