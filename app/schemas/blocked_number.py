"""Schemas for the owner-side blocked-number list."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_PHONE_RE = re.compile(r"^\+?[0-9 ]{3,20}$")


class BlockedNumberCreate(BaseModel):
    phone_number: str = Field(min_length=3, max_length=20)
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        cleaned = value.strip()
        if not _PHONE_RE.match(cleaned):
            raise ValueError("phone_number must contain only digits, optional leading + and spaces")
        return cleaned

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class BlockedNumberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    phone_number: str
    reason: str | None
    created_at: datetime
