"""FASE 2 tests: database, models, validation, isolation, error handling."""

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import inspect, text

from app.models import BlockedNumber, CallRecord, SpamReport, Direction
from app.schemas.blocked_number import BlockedNumberCreate
from app.schemas.call_record import CallRecordCreate, CallRecordUpdate, SpamReportCreate
from app.services import call_record_service as svc
from app.services.call_record_service import ConflictError, DatabaseError, NotFoundError

OWNER_A = "owner-a"
OWNER_B = "owner-b"


def _record_data(**overrides) -> CallRecordCreate:
    base = dict(direction=Direction.INCOMING, phone_number="+39 012 3456", duration_seconds=120)
    base.update(overrides)
    return CallRecordCreate(**base)


def test_create_tables(db_engine):
    inspector = inspect(db_engine)
    tables = set(inspector.get_table_names())
    assert {"call_records", "spam_reports", "blocked_numbers"} <= tables


def test_model_indexes_created(db_engine):
    """Regression: indexes declared on the models must exist."""
    inspector = inspect(db_engine)
    names = {ix["name"] for ix in inspector.get_indexes("call_records")}
    assert {"ix_call_records_owner_id", "ix_call_records_phone_number", "ix_call_records_is_spam"} <= names


def test_direction_stored_as_value(session, db_engine):
    """Regression: the DB must store the enum *value* ("incoming"),
    consistent with the Alembic migration CHECK constraint."""
    record = svc.create_call_record(session, OWNER_A, _record_data())
    stored = session.execute(
        text("SELECT direction FROM call_records WHERE id = :id"), {"id": record.id}
    ).scalar_one()
    assert stored == "incoming"


def test_sqlite_foreign_keys_enforced(session):
    """Regression: SQLite runs with PRAGMA foreign_keys=ON, so inserting a
    spam report for a nonexistent call record must fail."""
    from sqlalchemy.exc import IntegrityError

    orphan = SpamReport(
        call_record_id="nonexistent", owner_id=OWNER_A, category="spam"
    )
    session.add(orphan)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_no_orphan_spam_reports_after_erase(session):
    """Regression: erasing all owner data must leave no orphan spam reports."""
    record = svc.create_call_record(session, OWNER_A, _record_data())
    svc.add_spam_report(session, OWNER_A, record.id, SpamReportCreate(category="spam"))
    svc.create_blocked_number(session, OWNER_A, BlockedNumberCreate(phone_number="+39 555"))
    svc.delete_all_for_owner(session, OWNER_A)
    remaining_reports = session.query(SpamReport).count()
    remaining_blocked = session.query(BlockedNumber).count()
    remaining_records = session.query(CallRecord).count()
    assert remaining_reports == 0
    assert remaining_blocked == 0
    assert remaining_records == 0


def test_no_orphan_spam_reports_after_purge(session):
    """Regression: retention purge must remove spam reports of purged records."""
    old = svc.create_call_record(session, OWNER_A, _record_data())
    svc.add_spam_report(session, OWNER_A, old.id, SpamReportCreate(category="spam"))
    old.call_at = datetime.now(timezone.utc) - timedelta(days=400)
    session.commit()
    svc.create_call_record(session, OWNER_A, _record_data())  # recent, must survive
    deleted = svc.purge_older_than(session, OWNER_A, days=365)
    assert deleted == 1
    assert session.query(SpamReport).count() == 0
    _, total = svc.list_call_records(session, OWNER_A)
    assert total == 1


def test_erase_isolated_to_owner(session):
    """Regression: erasing owner A must not touch owner B's data."""
    rec_a = svc.create_call_record(session, OWNER_A, _record_data())
    svc.add_spam_report(session, OWNER_A, rec_a.id, SpamReportCreate(category="spam"))
    rec_b = svc.create_call_record(session, OWNER_B, _record_data())
    svc.add_spam_report(session, OWNER_B, rec_b.id, SpamReportCreate(category="fraud"))
    svc.delete_all_for_owner(session, OWNER_A)
    items_b, total_b = svc.list_call_records(session, OWNER_B)
    assert total_b == 1
    assert session.query(SpamReport).filter(SpamReport.owner_id == OWNER_B).count() == 1


def test_insert_and_read(session):
    record = svc.create_call_record(session, OWNER_A, _record_data())
    assert record.id
    assert record.phone_number == "+39 012 3456"
    assert record.direction == Direction.INCOMING
    fetched = svc.get_call_record(session, OWNER_A, record.id)
    assert fetched.id == record.id


def test_private_number_without_phone(session):
    record = svc.create_call_record(
        session, OWNER_A, _record_data(is_private_number=True, phone_number=None)
    )
    assert record.is_private_number is True
    assert record.phone_number is None


def test_update(session):
    record = svc.create_call_record(session, OWNER_A, _record_data())
    updated = svc.update_call_record(
        session, OWNER_A, record.id, CallRecordUpdate(notes="nota", is_spam=True)
    )
    assert updated.notes == "nota"
    assert updated.is_spam is True


def test_delete(session):
    record = svc.create_call_record(session, OWNER_A, _record_data())
    svc.delete_call_record(session, OWNER_A, record.id)
    with pytest.raises(NotFoundError):
        svc.get_call_record(session, OWNER_A, record.id)


def test_validation_invalid_phone():
    with pytest.raises(ValidationError):
        _record_data(phone_number="not-a-number!")


def test_validation_private_number_with_phone_forbidden():
    with pytest.raises(ValidationError):
        _record_data(is_private_number=True)


def test_validation_duration_bounds():
    with pytest.raises(ValidationError):
        _record_data(duration_seconds=-5)
    with pytest.raises(ValidationError):
        _record_data(duration_seconds=100000)


def test_validation_spam_category():
    with pytest.raises(ValidationError):
        SpamReportCreate(category="unknown-category")


def test_owner_isolation(session):
    record = svc.create_call_record(session, OWNER_A, _record_data())
    with pytest.raises(NotFoundError):
        svc.get_call_record(session, OWNER_B, record.id)
    svc.create_call_record(session, OWNER_B, _record_data())
    items_a, total_a = svc.list_call_records(session, OWNER_A)
    items_b, total_b = svc.list_call_records(session, OWNER_B)
    assert total_a == 1 and total_b == 1
    assert items_a[0].owner_id == OWNER_A
    assert items_b[0].owner_id == OWNER_B


def test_spam_report_and_cascade(session):
    record = svc.create_call_record(session, OWNER_A, _record_data())
    report = svc.add_spam_report(session, OWNER_A, record.id, SpamReportCreate(category="spam"))
    assert record.is_spam is True
    svc.delete_call_record(session, OWNER_A, record.id)
    assert session.get(SpamReport, report.id) is None


def test_blocked_number_conflict(session):
    svc.create_blocked_number(session, OWNER_A, BlockedNumberCreate(phone_number="+39 012 3456"))
    with pytest.raises(ConflictError):
        svc.create_blocked_number(session, OWNER_A, BlockedNumberCreate(phone_number="+39 012 3456"))
    # Same number for another owner is allowed (isolation).
    svc.create_blocked_number(session, OWNER_B, BlockedNumberCreate(phone_number="+39 012 3456"))


def test_blocked_number_isolation(session):
    blocked = svc.create_blocked_number(session, OWNER_A, BlockedNumberCreate(phone_number="+39 999"))
    with pytest.raises(NotFoundError):
        svc.delete_blocked_number(session, OWNER_B, blocked.id)


def test_retention_purge(session):
    old = svc.create_call_record(session, OWNER_A, _record_data())
    old.call_at = datetime.now(timezone.utc) - timedelta(days=400)
    session.commit()
    svc.create_call_record(session, OWNER_A, _record_data())
    deleted = svc.purge_older_than(session, OWNER_A, days=365)
    assert deleted == 1
    _, total = svc.list_call_records(session, OWNER_A)
    assert total == 1


def test_database_error_wrapped(session, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError

    record = svc.create_call_record(session, OWNER_A, _record_data())
    monkeypatch.setattr(type(session), "commit", lambda self: (_ for _ in ()).throw(SQLAlchemyError("boom")))
    with pytest.raises(DatabaseError):
        svc.update_call_record(session, OWNER_A, record.id, CallRecordUpdate(notes="x"))
