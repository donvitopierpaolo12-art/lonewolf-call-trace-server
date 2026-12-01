"""Call record endpoints. All routes require owner authentication."""

import logging

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.auth import require_owner
from app.db.session import get_db
from app.models.call_record import Direction
from app.schemas.blocked_number import BlockedNumberCreate, BlockedNumberRead
from app.schemas.call_record import (
    CallRecordCreate,
    CallRecordList,
    CallRecordRead,
    CallRecordUpdate,
    SpamReportCreate,
    SpamReportRead,
)
from app.services import call_record_service as svc
from app.services.call_record_service import ConflictError, DatabaseError, NotFoundError

logger = logging.getLogger(__name__)

router = APIRouter(dependencies=[Depends(require_owner)])


@router.post("", response_model=CallRecordRead, status_code=status.HTTP_201_CREATED)
async def create_call_record(
    payload: CallRecordCreate,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> CallRecordRead:
    record = svc.create_call_record(db, owner_id, payload)
    return CallRecordRead.model_validate(record)


@router.get("", response_model=CallRecordList)
async def list_call_records(
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    direction: Direction | None = None,
    spam_only: bool = False,
) -> CallRecordList:
    items, total = svc.list_call_records(
        db, owner_id, limit=limit, offset=offset, direction=direction, spam_only=spam_only
    )
    return CallRecordList(
        items=[CallRecordRead.model_validate(item) for item in items], total=total
    )


@router.get("/{record_id}", response_model=CallRecordRead)
async def get_call_record(
    record_id: str,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> CallRecordRead:
    try:
        record = svc.get_call_record(db, owner_id, record_id)
    except NotFoundError:
        raise NotFoundErrorHTTP() from None
    return CallRecordRead.model_validate(record)


class NotFoundErrorHTTP(Exception):
    pass


@router.patch("/{record_id}", response_model=CallRecordRead)
async def update_call_record(
    record_id: str,
    payload: CallRecordUpdate,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> CallRecordRead:
    try:
        record = svc.update_call_record(db, owner_id, record_id, payload)
    except NotFoundError:
        raise NotFoundErrorHTTP() from None
    return CallRecordRead.model_validate(record)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_call_record(
    record_id: str,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> None:
    try:
        svc.delete_call_record(db, owner_id, record_id)
    except NotFoundError:
        raise NotFoundErrorHTTP() from None


@router.delete("", status_code=status.HTTP_200_OK)
async def erase_my_data(
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> dict:
    """Right to erasure: delete every call record of the calling owner."""
    deleted = svc.delete_all_for_owner(db, owner_id)
    return {"deleted": deleted}


@router.post("/{record_id}/spam-reports", response_model=SpamReportRead, status_code=201)
async def add_spam_report(
    record_id: str,
    payload: SpamReportCreate,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> SpamReportRead:
    try:
        report = svc.add_spam_report(db, owner_id, record_id, payload)
    except NotFoundError:
        raise NotFoundErrorHTTP() from None
    return SpamReportRead.model_validate(report)


@router.post("/maintenance/purge", status_code=200)
async def purge_old_records(
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
    days: int = Query(default=0, ge=0, le=3650),
) -> dict:
    """Apply the configurable retention policy to the calling owner's data."""
    from app.core.config import get_settings

    effective = days or get_settings().RETENTION_DAYS
    deleted = svc.purge_older_than(db, owner_id, effective)
    return {"deleted": deleted, "retention_days": effective}
