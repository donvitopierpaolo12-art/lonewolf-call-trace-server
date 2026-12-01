"""Regression tests for the owner audit log and authentication lockout."""


def test_audit_log_records_owner_actions_and_isolates_owners(client):
    token_a = {"Authorization": "Bearer token-a"}
    token_b = {"Authorization": "Bearer token-b"}
    created = client.post(
        "/call-records",
        json={"direction": "incoming", "duration_seconds": 30},
        headers=token_a,
    )
    assert created.status_code == 201

    own_events = client.get("/audit/events", headers=token_a)
    assert own_events.status_code == 200
    body = own_events.json()
    assert body["total"] == 1
    assert body["items"][0]["action"] == "call_record.created"
    assert body["items"][0]["resource_type"] == "call_record"
    assert "phone_number" not in own_events.text

    other_events = client.get("/audit/events", headers=token_b)
    assert other_events.status_code == 200
    assert other_events.json() == {"items": [], "total": 0}


def test_audit_log_is_cleared_by_owner_data_erasure(client):
    token = {"Authorization": "Bearer token-a"}
    created = client.post(
        "/call-records",
        json={"direction": "missed"},
        headers=token,
    )
    assert created.status_code == 201
    assert client.get("/audit/events", headers=token).json()["total"] == 1

    erased = client.delete("/call-records", headers=token)
    assert erased.status_code == 200
    assert client.get("/audit/events", headers=token).json()["total"] == 0


def test_failed_authentication_attempts_trigger_temporary_lockout(client, monkeypatch):
    from app.core.auth import _clear_auth_failures
    from app.core.config import get_settings

    monkeypatch.setenv("AUTH_FAILURE_LIMIT", "2")
    monkeypatch.setenv("AUTH_LOCKOUT_SECONDS", "60")
    get_settings.cache_clear()
    _clear_auth_failures()
    try:
        wrong = {"Authorization": "Bearer definitely-wrong"}
        assert client.get("/call-records", headers=wrong).status_code == 401
        assert client.get("/call-records", headers=wrong).status_code == 401
        locked = client.get("/call-records", headers=wrong)
        assert locked.status_code == 429
        assert int(locked.headers["Retry-After"]) > 0
    finally:
        _clear_auth_failures()
        get_settings.cache_clear()
