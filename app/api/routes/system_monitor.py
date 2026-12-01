"""Authenticated system health and dependency monitoring."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.auth import require_owner
from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(
    prefix="/system",
    tags=["system-monitor"],
    dependencies=[Depends(require_owner)],
)


@router.get("/monitor")
async def system_monitor(db: Session = Depends(get_db)) -> dict:
    """Check database connectivity and configured AI integration without calling it."""
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
        database_status = "ok"
    except SQLAlchemyError:
        database_status = "unavailable"

    ai_status = "configured" if settings.MISTRAL_API_KEY.strip() else "not_configured"
    overall = "ok" if database_status == "ok" else "degraded"
    return {
        "status": overall,
        "checked_at": datetime.now(UTC).isoformat(),
        "application": {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
        },
        "components": {
            "database": database_status,
            "ai_provider": ai_status,
        },
        "details": {
            "ai_model": settings.MISTRAL_MODEL if ai_status == "configured" else None,
            "ai_check": "configuration_only_no_external_request",
        },
    }
