"""Tests for authenticated, aggregate-only AI report generation."""

from app.ai.contracts import AgentAnalysis, FinalReport
from app.ai.dependencies import get_ai_provider


TOKEN_A = {"Authorization": "Bearer token-a"}


class FakeReportProvider:
    def __init__(self):
        self.payloads = []

    async def generate_structured(self, *, system_prompt, payload, response_model):
        self.payloads.append(payload)
        if response_model is AgentAnalysis:
            return AgentAnalysis(
                agent="sentinel" if len(self.payloads) == 1 else "shadow",
                summary="Verifica di test",
                findings=[],
            )
        return FinalReport(
            title="Rapporto LONEWOLF",
            executive_summary="Rapporto generato sui dati aggregati.",
            overall_confidence=0.5,
        )


def test_ai_report_requires_authentication(client):
    assert client.post("/ai/reports").status_code == 401


def test_ai_report_returns_validated_report_and_only_aggregate_data(client):
    client.post(
        "/call-records",
        json={"direction": "incoming", "phone_number": "+39 333 1234567"},
        headers=TOKEN_A,
    )
    fake = FakeReportProvider()
    from app.main import app

    app.dependency_overrides[get_ai_provider] = lambda: fake
    try:
        response = client.post("/ai/reports?days=30", headers=TOKEN_A)
    finally:
        app.dependency_overrides.pop(get_ai_provider, None)

    assert response.status_code == 200
    assert response.json()["title"] == "Rapporto LONEWOLF"
    assert response.headers["cache-control"] == "no-store"
    assert len(fake.payloads) == 3
    serialized = str(fake.payloads)
    assert "+39 333 1234567" not in serialized
    assert "phone_number" not in serialized


def test_ai_report_rejects_invalid_period(client):
    assert client.post("/ai/reports?days=0", headers=TOKEN_A).status_code == 422
