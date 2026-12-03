"""Tests for authenticated security posture and system monitoring endpoints."""


def test_security_status_requires_authentication(client):
    response = client.get("/security/status")
    assert response.status_code == 401


def test_security_status_never_exposes_secrets(client, monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "do-not-return-this-secret")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        response = client.get(
            "/security/status",
            headers={"Authorization": "Bearer token-a"},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "do-not-return-this-secret" not in response.text
    assert "token-a" not in response.text


def test_system_monitor_reports_database_and_ai_configuration(client, monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        response = client.get(
            "/system/monitor",
            headers={"Authorization": "Bearer token-a"},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["components"]["database"] == "ok"
    assert body["components"]["ai_provider"] == "not_configured"
    assert body["details"]["ai_check"] == "configuration_only_no_external_request"


def test_system_monitor_requires_authentication(client):
    response = client.get("/system/monitor")
    assert response.status_code == 401
