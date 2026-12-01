"""CallRecord model: a call voluntarily provided by its owner."""

from enum import StrEnum
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.spam_report import SpamReport


def _new_id() -> str:
    return uuid.uuid4().hex


class Direction(StrEnum):
    """Call direction, as declared by the owner."""

    INCOMING = "incoming"
    OUTGOING = "outgoing"
    MISSED = "missed"


class CallRecord(Base, TimestampMixin):
    __tablename__ = "call_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    # Optional: absent when the number is private or not available.
    phone_number: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)

    call_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Store the *value* ("incoming"), not the member name ("INCOMING"),
    # so the database stays consistent with the Alembic migration.
    direction: Mapped[Direction] = mapped_column(
        Enum(
            Direction,
            name="direction",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    is_private_number: Mapped[bool] = mapped_column(nullable=False, default=False)
    is_spam: Mapped[bool] = mapped_column(nullable=False, default=False, index=True)

    # Voluntary notes, data-minimized (max length enforced in schemas).
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    spam_reports: Mapped[list["SpamReport"]] = relationship(
        back_populates="call_record",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    # server_default mirrors the Alembic migration (coherent metadata).
    spam_report_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    def __repr__(self) -> str:  # no phone number in logs
        return f"<CallRecord id={self.id} owner={self.owner_id} direction={self.direction.value}>"
