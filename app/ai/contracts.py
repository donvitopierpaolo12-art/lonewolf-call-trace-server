"""Typed contracts shared by LONEWOLF AI agents and providers."""

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AnalyticsContext(StrictModel):
    """Minimized, aggregate-only data. Never place phone numbers or free text here."""

    period_days: int = Field(ge=1, le=3650)
    total_calls: int = Field(ge=0)
    incoming_calls: int = Field(ge=0)
    outgoing_calls: int = Field(ge=0)
    missed_calls: int = Field(ge=0)
    spam_calls: int = Field(ge=0)
    spam_reports: int = Field(ge=0)
    blocked_numbers: int = Field(ge=0)
    reports_by_category: dict[str, int]


class AgentFinding(StrictModel):
    title: str = Field(min_length=1, max_length=160)
    observation: str = Field(min_length=1, max_length=1200)
    evidence: list[str] = Field(default_factory=list, max_length=8)
    confidence: float = Field(ge=0, le=1)
    classification: str = Field(pattern=r"^(fact|hypothesis|insufficient_data)$")


class AgentAnalysis(StrictModel):
    agent: str = Field(pattern=r"^(sentinel|shadow)$")
    summary: str = Field(min_length=1, max_length=2400)
    findings: list[AgentFinding] = Field(default_factory=list, max_length=20)
    limitations: list[str] = Field(default_factory=list, max_length=12)


class FinalReport(StrictModel):
    title: str = Field(min_length=1, max_length=160)
    executive_summary: str = Field(min_length=1, max_length=3000)
    key_findings: list[AgentFinding] = Field(default_factory=list, max_length=20)
    disagreements: list[str] = Field(default_factory=list, max_length=12)
    limitations: list[str] = Field(default_factory=list, max_length=16)
    recommended_next_steps: list[str] = Field(default_factory=list, max_length=10)
    overall_confidence: float = Field(ge=0, le=1)
    disclaimer: str = (
        "Analisi statistica dei soli dati forniti dall'utente; non identifica persone "
        "e non dimostra da sola condotte illecite."
    )
