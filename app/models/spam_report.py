"""SpamReport model: an owner-reported spam classification of a call."""

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.call_record import _new_id

if TYPE_CHECKING:
    from app.models.call_record import CallRecord


class SpamReport(Base, TimestampMixin):
    __tablename__ = "spam_reports"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    call_record_id: Mapped[str] = mapped_column(
        ForeignKey("call_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Denormalized for owner isolation queries on reports themselves.
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    category: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    call_record: Mapped["CallRecord"] = relationship(back_populates="spam_reports")

    def __repr__(self) -> str:
        return f"<SpamReport id={self.id} call_record={self.call_record_id}>"
