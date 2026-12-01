"""Owner-scoped aggregate analytics endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auth import require_owner
from app.db.session import get_db
from app.schemas.analytics import AnalyticsSummary
from app.services.call_record_service import get_owner_analytics

router = APIRouter(
    prefix="/analytics",
    tags=["analytics"],
    dependencies=[Depends(require_owner)],
)


@router.get("/summary", response_model=AnalyticsSummary)
async def analytics_summary(
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
    days: int = Query(default=30, ge=1, le=3650),
) -> AnalyticsSummary:
    """Return aggregate call and spam statistics for the authenticated owner."""
    return AnalyticsSummary.model_validate(get_owner_analytics(db, owner_id, days))
