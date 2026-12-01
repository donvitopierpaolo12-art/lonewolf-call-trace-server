"""Service layer for call records and related data.

Every function is scoped to an explicit owner_id: no function can ever
read or mutate data belonging to another owner. Phone numbers are never
logged and never appear in error messages.

Bulk deletions explicitly remove child rows (spam_reports) and other
owner entities (blocked_numbers) so that no orphans can survive, on any
backend, even if foreign-key enforcement were unavailable.
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import AuditEvent, BlockedNumber, CallRecord, Direction, SpamReport
from app.schemas.blocked_number import BlockedNumberCreate
from app.schemas.call_record import CallRecordCreate, CallRecordUpdate, SpamReportCreate
from app.services.audit_service import record_audit_event

logger = logging.getLogger(__name__)


class NotFoundError(Exception):
    """Requested resource does not exist for this owner."""


class ConflictError(Exception):
    """Resource conflicts with existing data (e.g. duplicate blocked number)."""


class DatabaseError(Exception):
    """Unexpected database failure. Safe to expose generically."""


def create_call_record(db: Session, owner_id: str, data: CallRecordCreate) -> CallRecord:
    record = CallRecord(
        owner_id=owner_id,
        phone_number=data.phone_number,
        call_at=data.call_at or datetime.now(UTC),
        duration_seconds=data.duration_seconds,
        direction=data.direction,
        is_private_number=data.is_private_number,
        is_spam=data.is_spam,
        notes=data.notes,
    )
    db.add(record)
    _flush_or_raise(db)
    record_audit_event(db, owner_id, "call_record.created", "call_record", record.id)
    _commit_or_raise(db)
    logger.info("Call record created for owner %s", owner_id)
    return record


def get_call_record(db: Session, owner_id: str, record_id: str) -> CallRecord:
    """Return the record only if it belongs to owner_id."""
    record = db.scalar(
        select(CallRecord).where(
            CallRecord.id == record_id,
            CallRecord.owner_id == owner_id,
        )
    )
    if record is None:
        # Same response for "not found" and "not yours": no existence leak.
        raise NotFoundError("Call record not found")
    return record


def list_call_records(
    db: Session,
    owner_id: str,
    limit: int = 50,
    offset: int = 0,
    direction: Direction | None = None,
    spam_only: bool = False,
) -> tuple[list[CallRecord], int]:
    """Return (items, total) for the owner, newest first."""
    query = select(CallRecord).where(CallRecord.owner_id == owner_id)
    count_query = select(func.count()).select_from(CallRecord).where(CallRecord.owner_id == owner_id)
    if direction is not None:
        query = query.where(CallRecord.direction == direction)
        count_query = count_query.where(CallRecord.direction == direction)
    if spam_only:
        query = query.where(CallRecord.is_spam.is_(True))
        count_query = count_query.where(CallRecord.is_spam.is_(True))
    total = db.scalar(count_query) or 0
    items = list(
        db.scalars(query.order_by(CallRecord.call_at.desc()).limit(limit).offset(offset))
    )
    return items, int(total)


def update_call_record(
    db: Session, owner_id: str, record_id: str, data: CallRecordUpdate
) -> CallRecord:
    record = get_call_record(db, owner_id, record_id)
    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(record, field, value)
    record_audit_event(db, owner_id, "call_record.updated", "call_record", record.id)
    _commit_or_raise(db)
    logger.info("Call record %s updated for owner %s", record_id, owner_id)
    return record


def delete_call_record(db: Session, owner_id: str, record_id: str) -> None:
    record = get_call_record(db, owner_id, record_id)
    # ORM delete: cascade loads and removes child spam_reports.
    record_audit_event(db, owner_id, "call_record.deleted", "call_record", record.id)
    db.delete(record)
    _commit_or_raise(db)
    logger.info("Call record %s deleted for owner %s", record_id, owner_id)


def delete_all_for_owner(db: Session, owner_id: str) -> int:
    """Erase ALL data of an owner (right to erasure).

    Atomically removes spam reports, blocked numbers and call records.
    Child rows are deleted explicitly (bulk deletes bypass ORM cascade),
    and the ON DELETE CASCADE remains as a backend-level safety net.
    """
    db.execute(delete(AuditEvent).where(AuditEvent.owner_id == owner_id))
    deleted_reports = db.execute(
        delete(SpamReport).where(SpamReport.owner_id == owner_id)
    ).rowcount
    deleted_records = db.execute(
        delete(CallRecord).where(CallRecord.owner_id == owner_id)
    ).rowcount
    deleted_blocked = db.execute(
        delete(BlockedNumber).where(BlockedNumber.owner_id == owner_id)
    ).rowcount
    _commit_or_raise(db)
    logger.info(
        "Erased data for owner %s: %s records, %s reports, %s blocked numbers",
        owner_id, deleted_records, deleted_reports, deleted_blocked,
    )
    return int(deleted_records or 0)


def purge_older_than(db: Session, owner_id: str, days: int) -> int:
    """Retention policy: delete the owner's records older than *days*.

    Spam reports of the affected records are removed first, so no orphans
    can remain regardless of backend foreign-key behavior.
    """
    if days <= 0:
        return 0
    cutoff = datetime.now(UTC) - timedelta(days=days)
    old_ids = select(CallRecord.id).where(
        CallRecord.owner_id == owner_id, CallRecord.call_at < cutoff
    )
    deleted_reports = db.execute(
        delete(SpamReport).where(SpamReport.call_record_id.in_(old_ids))
    ).rowcount
    deleted = db.execute(
        delete(CallRecord).where(CallRecord.owner_id == owner_id, CallRecord.call_at < cutoff)
    ).rowcount
    if deleted:
        record_audit_event(db, owner_id, "call_record.retention_purged", "call_record")
    _commit_or_raise(db)
    if deleted:
        logger.info("Retention purge for owner %s: %s records, %s reports", owner_id, deleted, deleted_reports)
    return int(deleted or 0)


def add_spam_report(
    db: Session, owner_id: str, record_id: str, data: SpamReportCreate
) -> SpamReport:
    record = get_call_record(db, owner_id, record_id)
    report = SpamReport(
        call_record_id=record.id,
        owner_id=owner_id,
        category=data.category,
        description=data.description,
    )
    record.is_spam = True
    record.spam_report_count += 1
    # Keep the ORM relationship and identity map synchronized for cascades.
    record.spam_reports.append(report)
    _flush_or_raise(db)
    record_audit_event(db, owner_id, "spam_report.created", "spam_report", report.id)
    _commit_or_raise(db)
    logger.info("Spam report added to record %s for owner %s", record_id, owner_id)
    return report


# --- Spam report queries and owner analytics ---


def list_spam_reports_for_record(
    db: Session, owner_id: str, record_id: str, limit: int = 50, offset: int = 0
) -> tuple[list[SpamReport], int]:
    """List reports for one record, after verifying that it belongs to the owner."""
    get_call_record(db, owner_id, record_id)
    query = select(SpamReport).where(
        SpamReport.owner_id == owner_id,
        SpamReport.call_record_id == record_id,
    )
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = list(
        db.scalars(query.order_by(SpamReport.created_at.desc()).limit(limit).offset(offset))
    )
    return items, int(total)


def get_owner_analytics(db: Session, owner_id: str, days: int) -> dict:
    """Return aggregate statistics using only records and reports owned by owner_id."""
    since = datetime.now(UTC) - timedelta(days=days)
    call_scope = (CallRecord.owner_id == owner_id, CallRecord.call_at >= since)
    report_scope = (SpamReport.owner_id == owner_id, SpamReport.created_at >= since)
    direction_rows = db.execute(
        select(CallRecord.direction, func.count(CallRecord.id))
        .where(*call_scope)
        .group_by(CallRecord.direction)
    ).all()
    directions = {direction.value: int(count) for direction, count in direction_rows}
    total_calls = db.scalar(select(func.count(CallRecord.id)).where(*call_scope)) or 0
    spam_calls = db.scalar(
        select(func.count(CallRecord.id)).where(*call_scope, CallRecord.is_spam.is_(True))
    ) or 0
    total_reports = db.scalar(
        select(func.count(SpamReport.id)).where(*report_scope)
    ) or 0
    blocked_numbers = db.scalar(
        select(func.count(BlockedNumber.id)).where(BlockedNumber.owner_id == owner_id)
    ) or 0
    category_rows = db.execute(
        select(SpamReport.category, func.count(SpamReport.id))
        .where(*report_scope)
        .group_by(SpamReport.category)
        .order_by(SpamReport.category)
    ).all()
    return {
        "period_days": days,
        "total_calls": int(total_calls),
        "incoming_calls": directions.get(Direction.INCOMING.value, 0),
        "outgoing_calls": directions.get(Direction.OUTGOING.value, 0),
        "missed_calls": directions.get(Direction.MISSED.value, 0),
        "spam_calls": int(spam_calls),
        "spam_reports": int(total_reports),
        "blocked_numbers": int(blocked_numbers),
        "reports_by_category": {category: int(count) for category, count in category_rows},
    }


# --- Blocked numbers ---


def create_blocked_number(db: Session, owner_id: str, data: BlockedNumberCreate) -> BlockedNumber:
    blocked = BlockedNumber(owner_id=owner_id, phone_number=data.phone_number, reason=data.reason)
    db.add(blocked)
    try:
        db.flush()
        record_audit_event(db, owner_id, "blocked_number.created", "blocked_number", blocked.id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Number already blocked") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Database error while blocking a number: %s", type(exc).__name__)
        raise DatabaseError("Database error") from exc
    return blocked


def list_blocked_numbers(db: Session, owner_id: str) -> list[BlockedNumber]:
    return list(
        db.scalars(
            select(BlockedNumber)
            .where(BlockedNumber.owner_id == owner_id)
            .order_by(BlockedNumber.created_at.desc())
        )
    )


def delete_blocked_number(db: Session, owner_id: str, blocked_id: str) -> None:
    blocked = db.scalar(
        select(BlockedNumber).where(
            BlockedNumber.id == blocked_id,
            BlockedNumber.owner_id == owner_id,
        )
    )
    if blocked is None:
        raise NotFoundError("Blocked number not found")
    record_audit_event(db, owner_id, "blocked_number.deleted", "blocked_number", blocked.id)
    db.delete(blocked)
    _commit_or_raise(db)


# --- helpers ---


def _flush_or_raise(db: Session) -> None:
    """Flush pending entities so generated identifiers are available to audit rows."""
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Data conflicts with existing records") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Database error: %s", type(exc).__name__)
        raise DatabaseError("Database error") from exc


def _commit_or_raise(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Data conflicts with existing records") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Database error: %s", type(exc).__name__)
        raise DatabaseError("Database error") from exc
