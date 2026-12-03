"""Tests for authenticated, aggregate-only AI report generation."""

# Keep explicit module aliases; Ruff/isort repeatedly misclassifies this local package block.
# ruff: noqa: I001

import app.ai.contracts as contracts
import app.ai.dependencies as dependencies
import app.ai.providers as providers


TOKEN_A = {"Authorization": "Bearer token-a"}


class FakeReportProvider:
    def __init__(self):
        self.payloads = []

    async def generate_structured(self, *, system_prompt, payload, response_model):
        self.payloads.append(payload)
        if response_model is contracts.AgentAnalysis:
            return contracts.AgentAnalysis(
                agent="sentinel" if len(self.payloads) == 1 else "shadow",
                summary="Verifica di test",
                findings=[],
            )
        return contracts.FinalReport(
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
    client.post(
        "/call-records",
        json={"direction": "outgoing"},
        headers={"Authorization": "Bearer token-b"},
    )
    fake = FakeReportProvider()
    from app.main import app

    app.dependency_overrides[dependencies.get_ai_provider] = lambda: fake
    try:
        response = client.post("/ai/reports?days=30", headers=TOKEN_A)
    finally:
        app.dependency_overrides.pop(dependencies.get_ai_provider, None)

    assert response.status_code == 200
    assert response.json()["title"] == "Rapporto LONEWOLF"
    assert response.headers["cache-control"] == "no-store"
    assert len(fake.payloads) == 3
    serialized = str(fake.payloads)
    assert "+39 333 1234567" not in serialized
    assert "phone_number" not in serialized
    assert fake.payloads[0]["analytics"]["total_calls"] == 1


def test_ai_report_rejects_invalid_period(client):
    assert client.post("/ai/reports?days=0", headers=TOKEN_A).status_code == 422


def test_ai_report_is_disabled_without_mistral_api_key(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("MISTRAL_API_KEY", "")
    get_settings.cache_clear()
    try:
        response = client.post("/ai/reports", headers=TOKEN_A)
    finally:
        get_settings.cache_clear()

    assert response.status_code == 503


class FailingProvider:
    def __init__(self, error):
        self.error = error

    async def generate_structured(self, *, system_prompt, payload, response_model):
        raise self.error


def test_ai_report_maps_provider_timeout_to_504(client):
    from app.main import app

    app.dependency_overrides[dependencies.get_ai_provider] = lambda: FailingProvider(
        providers.AIProviderTimeout("internal timeout")
    )
    try:
        response = client.post("/ai/reports", headers=TOKEN_A)
    finally:
        app.dependency_overrides.pop(dependencies.get_ai_provider, None)

    assert response.status_code == 504
    assert "internal timeout" not in response.text


def test_ai_report_maps_provider_error_to_502(client):
    from app.main import app

    app.dependency_overrides[dependencies.get_ai_provider] = lambda: FailingProvider(
        providers.AIProviderError("upstream failure")
    )
    try:
        response = client.post("/ai/reports", headers=TOKEN_A)
    finally:
        app.dependency_overrides.pop(dependencies.get_ai_provider, None)

    assert response.status_code == 502
    assert "upstream failure" not in response.text
