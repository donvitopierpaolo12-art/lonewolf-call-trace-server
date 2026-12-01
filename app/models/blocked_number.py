"""BlockedNumber model: a number the owner decided to block locally.

This is a user-side preference list only. It does not interact with any
telephony network or operator system.
"""

import uuid

from sqlalchemy import String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.models.call_record import _new_id


class BlockedNumber(Base, TimestampMixin):
    __tablename__ = "blocked_numbers"
    __table_args__ = (
        UniqueConstraint("owner_id", "phone_number", name="uq_blocked_owner_number"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    phone_number: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:  # no phone number in logs
        return f"<BlockedNumber id={self.id} owner={self.owner_id}>"
