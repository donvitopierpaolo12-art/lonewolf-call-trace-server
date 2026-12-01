"""FASE 2 API tests: auth enforcement, CRUD, isolation via HTTP."""

from fastapi.testclient import TestClient

TOKEN_A = {"Authorization": "Bearer token-a"}
TOKEN_B = {"Authorization": "Bearer token-b"}


def _payload(**overrides) -> dict:
    base = {
        "phone_number": "+39 012 3456",
        "direction": "incoming",
        "duration_seconds": 60,
        "notes": "chiamata legittima fornita dall'utente",
    }
    base.update(overrides)
    return base


def test_data_endpoints_disabled_without_auth_config(no_auth_env):
    """Regression: this test must not depend on the client fixture, which
    pulls in auth_env and would re-enable OWNER_TOKENS after no_auth_env."""
    from app.main import app

    with TestClient(app) as c:
        response = c.get("/call-records")
        assert response.status_code == 503
        assert "authentication is not configured" in response.json()["error"]["message"]


def test_missing_token_401(client):
    response = client.get("/call-records")
    assert response.status_code == 401


def test_invalid_token_401(client):
    response = client.get("/call-records", headers={"Authorization": "Bearer wrong"})
    assert response.status_code == 401


def test_create_and_get_record(client):
    created = client.post("/call-records", json=_payload(), headers=TOKEN_A)
    assert created.status_code == 201
    body = created.json()
    assert body["phone_number"] == "+39 012 3456"
    assert body["direction"] == "incoming"

    fetched = client.get(f"/call-records/{body['id']}", headers=TOKEN_A)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]


def test_create_private_number_record(client):
    created = client.post(
        "/call-records",
        json={"direction": "missed", "is_private_number": True},
        headers=TOKEN_A,
    )
    assert created.status_code == 201
    body = created.json()
    assert body["is_private_number"] is True
    assert body["phone_number"] is None


def test_owner_isolation_via_api(client):
    created = client.post("/call-records", json=_payload(), headers=TOKEN_A)
    record_id = created.json()["id"]
    # Owner B cannot read owner A's record.
    assert client.get(f"/call-records/{record_id}", headers=TOKEN_B).status_code == 404
    # Owner B cannot delete it either.
    assert client.delete(f"/call-records/{record_id}", headers=TOKEN_B).status_code == 404
    # Owner A still sees it.
    assert client.get(f"/call-records/{record_id}", headers=TOKEN_A).status_code == 200


def test_update_and_delete(client):
    created = client.post("/call-records", json=_payload(), headers=TOKEN_A)
    record_id = created.json()["id"]
    patched = client.patch(
        f"/call-records/{record_id}", json={"notes": "aggiornata", "is_spam": True}, headers=TOKEN_A
    )
    assert patched.status_code == 200
    assert patched.json()["notes"] == "aggiornata"
    deleted = client.delete(f"/call-records/{record_id}", headers=TOKEN_A)
    assert deleted.status_code == 204
    assert client.get(f"/call-records/{record_id}", headers=TOKEN_A).status_code == 404


def test_validation_error_422(client):
    response = client.post("/call-records", json=_payload(phone_number="abc!"), headers=TOKEN_A)
    assert response.status_code == 422
    # Private number must not carry a phone number.
    response = client.post(
        "/call-records", json=_payload(is_private_number=True), headers=TOKEN_A
    )
    assert response.status_code == 422
    # Error body must not echo internal details.
    assert "stack" not in response.text.lower()


def test_erase_all_endpoint(client):
    client.post("/call-records", json=_payload(), headers=TOKEN_A)
    client.post("/call-records", json=_payload(direction="missed"), headers=TOKEN_A)
    erased = client.delete("/call-records", headers=TOKEN_A)
    assert erased.status_code == 200
    assert erased.json()["deleted"] == 2
    assert client.get("/call-records", headers=TOKEN_A).json()["total"] == 0


def test_spam_report_endpoint(client):
    created = client.post("/call-records", json=_payload(), headers=TOKEN_A)
    record_id = created.json()["id"]
    report = client.post(
        f"/call-records/{record_id}/spam-reports",
        json={"category": "spam", "description": "richieste insistenti"},
        headers=TOKEN_A,
    )
    assert report.status_code == 201
    assert client.get(f"/call-records/{record_id}", headers=TOKEN_A).json()["is_spam"] is True


def test_blocked_numbers_flow(client):
    created = client.post(
        "/blocked-numbers", json={"phone_number": "+39 555 000"}, headers=TOKEN_A
    )
    assert created.status_code == 201
    listing = client.get("/blocked-numbers", headers=TOKEN_A)
    assert listing.status_code == 200
    assert len(listing.json()) == 1
    # Owner B sees nothing (isolation).
    assert client.get("/blocked-numbers", headers=TOKEN_B).json() == []
    # Duplicate blocked number is rejected.
    assert client.post("/blocked-numbers", json={"phone_number": "+39 555 000"}, headers=TOKEN_A).status_code == 409
    blocked_id = created.json()["id"]
    assert client.delete(f"/blocked-numbers/{blocked_id}", headers=TOKEN_A).status_code == 204


def test_purge_explicit_zero_disables_configured_retention(client, monkeypatch):
    from datetime import UTC, datetime, timedelta

    from app.core.config import get_settings

    monkeypatch.setenv("RETENTION_DAYS", "365")
    get_settings.cache_clear()
    try:
        old_call_at = (datetime.now(UTC) - timedelta(days=400)).isoformat()
        created = client.post(
            "/call-records",
            json=_payload(call_at=old_call_at),
            headers=TOKEN_A,
        )
        assert created.status_code == 201

        response = client.post(
            "/call-records/maintenance/purge?days=0",
            headers=TOKEN_A,
        )
        assert response.status_code == 200
        assert response.json() == {"deleted": 0, "retention_days": 0}
        assert client.get("/call-records", headers=TOKEN_A).json()["total"] == 1
    finally:
        get_settings.cache_clear()



def test_spam_reports_list_is_paginated_and_owner_scoped(client):
    first = client.post("/call-records", json=_payload(), headers=TOKEN_A).json()
    second = client.post("/call-records", json=_payload(direction="missed"), headers=TOKEN_A).json()
    one = client.post(
        f"/call-records/{first['id']}/spam-reports",
        json={"category": "spam", "description": "prima"},
        headers=TOKEN_A,
    )
    two = client.post(
        f"/call-records/{first['id']}/spam-reports",
        json={"category": "fraud", "description": "seconda"},
        headers=TOKEN_A,
    )
    assert one.status_code == 201
    assert two.status_code == 201
    page = client.get(f"/call-records/{first['id']}/spam-reports?limit=1", headers=TOKEN_A)
    assert page.status_code == 200
    assert page.json()["total"] == 2
    assert len(page.json()["items"]) == 1
    assert client.get(
        f"/call-records/{first['id']}/spam-reports", headers=TOKEN_B
    ).status_code == 404
    assert client.get(
        f"/call-records/{second['id']}/spam-reports", headers=TOKEN_A
    ).json() == {"items": [], "total": 0}
