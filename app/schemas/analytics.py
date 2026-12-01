"""Response schema for owner-scoped analytics."""

from pydantic import BaseModel, Field


class AnalyticsSummary(BaseModel):
    """Aggregate statistics for the authenticated owner."""

    period_days: int = Field(ge=1, le=3650)
    total_calls: int = Field(ge=0)
    incoming_calls: int = Field(ge=0)
    outgoing_calls: int = Field(ge=0)
    missed_calls: int = Field(ge=0)
    spam_calls: int = Field(ge=0)
    spam_reports: int = Field(ge=0)
    blocked_numbers: int = Field(ge=0)
    reports_by_category: dict[str, int]
