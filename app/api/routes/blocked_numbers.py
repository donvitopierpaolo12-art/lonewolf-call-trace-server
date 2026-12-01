"""Owner-side blocked number endpoints. All routes require authentication."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import require_owner
from app.db.session import get_db
from app.schemas.blocked_number import BlockedNumberCreate, BlockedNumberRead
from app.services import call_record_service as svc
from app.services.call_record_service import ConflictError, DatabaseError, NotFoundError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/blocked-numbers", tags=["blocked-numbers"])


@router.post("", response_model=BlockedNumberRead, status_code=status.HTTP_201_CREATED)
async def create_blocked_number(
    payload: BlockedNumberCreate,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> BlockedNumberRead:
    try:
        blocked = svc.create_blocked_number(db, owner_id, payload)
    except ConflictError:
        raise HTTPException(status_code=409, detail="Number already blocked") from None
    except DatabaseError:
        raise HTTPException(status_code=500, detail="Internal server error") from None
    return BlockedNumberRead.model_validate(blocked)


@router.get("", response_model=list[BlockedNumberRead])
async def list_blocked_numbers(
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> list[BlockedNumberRead]:
    items = svc.list_blocked_numbers(db, owner_id)
    return [BlockedNumberRead.model_validate(item) for item in items]


@router.delete("/{blocked_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_blocked_number(
    blocked_id: str,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> None:
    try:
        svc.delete_blocked_number(db, owner_id, blocked_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Blocked number not found") from None
