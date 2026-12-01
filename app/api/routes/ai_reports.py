"""Owner-scoped AI report generation endpoint."""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.ai.contracts import AnalyticsContext, FinalReport
from app.ai.dependencies import get_ai_provider
from app.ai.orchestrator import MultiAgentOrchestrator
from app.ai.providers import AIProviderError, AIProviderTimeout, StructuredAIProvider
from app.core.auth import require_owner
from app.db.session import get_db
from app.schemas.analytics import AnalyticsSummary
from app.services.call_record_service import get_owner_analytics

router = APIRouter(
    prefix="/ai",
    tags=["ai-reports"],
    dependencies=[Depends(require_owner)],
)


@router.post("/reports", response_model=FinalReport)
async def create_ai_report(
    response: Response,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
    provider: StructuredAIProvider | None = Depends(get_ai_provider),
    days: int = Query(default=30, ge=1, le=3650),
) -> FinalReport:
    """Generate an AI report from aggregate statistics belonging to this owner."""
    response.headers["Cache-Control"] = "no-store"
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI provider is not configured",
        )
    summary = AnalyticsSummary.model_validate(get_owner_analytics(db, owner_id, days))
    context = AnalyticsContext.model_validate(summary.model_dump())
    try:
        return await MultiAgentOrchestrator(provider).create_report(context)
    except AIProviderTimeout:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="AI provider timed out; no report was generated",
        ) from None
    except (AIProviderError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI report generation failed validation or provider processing",
        ) from None
