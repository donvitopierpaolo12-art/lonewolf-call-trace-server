"""Read-only, owner-scoped audit log."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auth import require_owner
from app.db.session import get_db
from app.schemas.audit_event import AuditEventList, AuditEventRead
from app.services.audit_service import list_audit_events

router = APIRouter(
    prefix="/audit",
    tags=["audit"],
    dependencies=[Depends(require_owner)],
)


@router.get("/events", response_model=AuditEventList)
async def get_audit_events(
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> AuditEventList:
    """Return only the authenticated owner's audit metadata."""
    items, total = list_audit_events(db, owner_id, limit=limit, offset=offset)
    return AuditEventList(
        items=[AuditEventRead.model_validate(item) for item in items],
        total=total,
    )
