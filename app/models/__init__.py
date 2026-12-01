"""ORM models package: importing registers every model on Base.metadata."""

from app.models.blocked_number import BlockedNumber
from app.models.call_record import CallRecord, Direction
from app.models.spam_report import SpamReport

__all__ = ["BlockedNumber", "CallRecord", "Direction", "SpamReport"]
