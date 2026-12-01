"""FASE 3 tests: owner-scoped analytics."""

TOKEN_A = {"Authorization": "Bearer token-a"}
TOKEN_B = {"Authorization": "Bearer token-b"}


def _call(direction: str, **extra) -> dict:
    payload = {"direction": direction, "phone_number": "+39 000 111"}
    payload.update(extra)
    return payload


def test_analytics_summary_aggregates_only_authenticated_owner(client):
    client.post("/call-records", json=_call("incoming"), headers=TOKEN_A)
    missed = client.post(
        "/call-records", json=_call("missed", is_spam=True), headers=TOKEN_A
    ).json()
    client.post(
        f"/call-records/{missed['id']}/spam-reports",
        json={"category": "fraud", "description": "segnalazione owner A"},
        headers=TOKEN_A,
    )
    client.post("/blocked-numbers", json={"phone_number": "+39 000 222"}, headers=TOKEN_A)

    foreign = client.post("/call-records", json=_call("outgoing"), headers=TOKEN_B).json()
    client.post(
        f"/call-records/{foreign['id']}/spam-reports",
        json={"category": "spam"},
        headers=TOKEN_B,
    )
    client.post("/blocked-numbers", json={"phone_number": "+39 000 333"}, headers=TOKEN_B)

    response = client.get("/analytics/summary?days=30", headers=TOKEN_A)
    assert response.status_code == 200
    assert response.json() == {
        "period_days": 30,
        "total_calls": 2,
        "incoming_calls": 1,
        "outgoing_calls": 0,
        "missed_calls": 1,
        "spam_calls": 1,
        "spam_reports": 1,
        "blocked_numbers": 1,
        "reports_by_category": {"fraud": 1},
    }


def test_analytics_requires_authentication(client):
    assert client.get("/analytics/summary").status_code == 401


def test_analytics_rejects_invalid_period(client):
    assert client.get("/analytics/summary?days=0", headers=TOKEN_A).status_code == 422
    assert client.get("/analytics/summary?days=3651", headers=TOKEN_A).status_code == 422
