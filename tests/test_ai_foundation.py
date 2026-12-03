"""Tests for provider-neutral multi-agent contracts and orchestration."""

import pytest

from app.ai.contracts import AgentAnalysis, AnalyticsContext, FinalReport
from app.ai.orchestrator import MultiAgentOrchestrator


class FakeProvider:
    def __init__(self):
        self.calls = []

    async def generate_structured(self, *, system_prompt, payload, response_model):
        self.calls.append((system_prompt, payload, response_model))
        if response_model is AgentAnalysis:
            agent = "sentinel" if len(self.calls) == 1 else "shadow"
            return AgentAnalysis(agent=agent, summary="Analisi di test", findings=[])
        return FinalReport(
            title="Rapporto di test",
            executive_summary="Dati insufficienti per conclusioni ulteriori.",
            overall_confidence=0.2,
        )


@pytest.fixture
def context():
    return AnalyticsContext(
        period_days=30,
        total_calls=12,
        incoming_calls=7,
        outgoing_calls=3,
        missed_calls=2,
        spam_calls=1,
        spam_reports=1,
        blocked_numbers=1,
        reports_by_category={"spam": 1},
    )


@pytest.mark.anyio
async def test_orchestrator_runs_three_agents_in_order(context):
    provider = FakeProvider()
    report = await MultiAgentOrchestrator(provider).create_report(context)

    assert report.title == "Rapporto di test"
    assert len(provider.calls) == 3
    assert "analytics" in provider.calls[0][1]
    assert "sentinel_analysis" in provider.calls[1][1]
    assert "shadow_verification" in provider.calls[2][1]


@pytest.mark.anyio
async def test_orchestrator_rejects_wrong_agent_identity(context):
    class InvalidProvider(FakeProvider):
        async def generate_structured(self, *, system_prompt, payload, response_model):
            if response_model is AgentAnalysis:
                return AgentAnalysis(agent="shadow", summary="wrong", findings=[])
            return await super().generate_structured(
                system_prompt=system_prompt, payload=payload, response_model=response_model
            )

    with pytest.raises(ValueError, match="invalid agent identity"):
        await MultiAgentOrchestrator(InvalidProvider()).create_report(context)


def test_analytics_contract_rejects_unexpected_personal_fields():
    payload = {
        "period_days": 30,
        "total_calls": 0,
        "incoming_calls": 0,
        "outgoing_calls": 0,
        "missed_calls": 0,
        "spam_calls": 0,
        "spam_reports": 0,
        "blocked_numbers": 0,
        "reports_by_category": {},
        "phone_number": "+390000000000",
    }
    with pytest.raises(ValueError):
        AnalyticsContext.model_validate(payload)
