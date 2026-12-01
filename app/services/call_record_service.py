"""Service layer for call records and related data.

Every function is scoped to an explicit owner_id: no function can ever
read or mutate data belonging to another owner. Phone numbers are never
logged and never appear in error messages.
"""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import BlockedNumber, CallRecord, Direction, SpamReport
from app.schemas.blocked_number import BlockedNumberCreate
from app.schemas.call_record import CallRecordCreate, CallRecordUpdate, SpamReportCreate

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
        call_at=data.call_at or datetime.now(timezone.utc),
        duration_seconds=data.duration_seconds,
        direction=data.direction,
        is_private_number=data.is_private_number,
        is_spam=data.is_spam,
        notes=data.notes,
    )
    db.add(record)
    _commit_or_raise(db)
    logger.info("Call record created for owner %s", owner_id)
    return record


def get_call_record(db: Session, owner_id: str, record_id: str) -> CallRecord:
    """Return the record only if it belongs to owner_id."""
    record = db.get(CallRecord, record_id)
    if record is None or record.owner_id != owner_id:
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
    _commit_or_raise(db)
    logger.info("Call record %s updated for owner %s", record_id, owner_id)
    return record


def delete_call_record(db: Session, owner_id: str, record_id: str) -> None:
    record = get_call_record(db, owner_id, record_id)
    db.delete(record)
    _commit_or_raise(db)
    logger.info("Call record %s deleted for owner %s", record_id, owner_id)


def delete_all_for_owner(db: Session, owner_id: str) -> int:
    """Erase all call data of an owner (data minimization / right to erasure)."""
    deleted = db.execute(delete(CallRecord).where(CallRecord.owner_id == owner_id)).rowcount
    _commit_or_raise(db)
    logger.info("Erased %s call records for owner %s", deleted, owner_id)
    return int(deleted or 0)


def purge_older_than(db: Session, owner_id: str, days: int) -> int:
    """Retention policy: delete the owner's records older than *days*."""
    if days <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    deleted = db.execute(
        delete(CallRecord).where(CallRecord.owner_id == owner_id, CallRecord.call_at < cutoff)
    ).rowcount
    _commit_or_raise(db)
    if deleted:
        logger.info("Retention purge: %s records removed for owner %s", deleted, owner_id)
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
    db.add(report)
    _commit_or_raise(db)
    logger.info("Spam report added to record %s for owner %s", record_id, owner_id)
    return report


# --- Blocked numbers ---


def create_blocked_number(db: Session, owner_id: str, data: BlockedNumberCreate) -> BlockedNumber:
    blocked = BlockedNumber(owner_id=owner_id, phone_number=data.phone_number, reason=data.reason)
    db.add(blocked)
    try:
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
    blocked = db.get(BlockedNumber, blocked_id)
    if blocked is None or blocked.owner_id != owner_id:
        raise NotFoundError("Blocked number not found")
    db.delete(blocked)
    _commit_or_raise(db)


# --- helpers ---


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
