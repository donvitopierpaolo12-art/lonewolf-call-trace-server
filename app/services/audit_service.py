"""Audit event helpers. Only fixed metadata is stored; never user payloads."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit_event import AuditEvent


def record_audit_event(
    db: Session,
    owner_id: str,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
) -> None:
    """Stage an audit event in the caller's transaction."""
    db.add(
        AuditEvent(
            owner_id=owner_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
        )
    )


def list_audit_events(
    db: Session, owner_id: str, limit: int = 50, offset: int = 0
) -> tuple[list[AuditEvent], int]:
    """List events belonging to one owner, newest first."""
    scope = AuditEvent.owner_id == owner_id
    total = db.scalar(select(func.count(AuditEvent.id)).where(scope)) or 0
    items = list(
        db.scalars(
            select(AuditEvent)
            .where(scope)
            .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return items, int(total)
