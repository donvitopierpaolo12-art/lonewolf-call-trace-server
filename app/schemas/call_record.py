"""Schemas for call records: strict input validation, data minimization."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.call_record import Direction

_PHONE_RE = re.compile(r"^\+?[0-9 ]{3,20}$")
_ALLOWED_SPAM_CATEGORIES = {"spam", "fraud", "harassment", "other"}


class CallRecordCreate(BaseModel):
    phone_number: str | None = Field(default=None, max_length=20)
    call_at: datetime | None = None
    duration_seconds: int | None = Field(default=None, ge=0, le=86_400)
    direction: Direction
    is_private_number: bool = False
    is_spam: bool = False
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not _PHONE_RE.match(cleaned):
            raise ValueError("phone_number must contain only digits, optional leading + and spaces")
        return cleaned

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def check_private_number(self) -> "CallRecordCreate":
        if self.is_private_number and self.phone_number is not None:
            raise ValueError("phone_number must be omitted when is_private_number is true")
        return self


class CallRecordUpdate(BaseModel):
    duration_seconds: int | None = Field(default=None, ge=0, le=86_400)
    is_spam: bool | None = None
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class SpamReportCreate(BaseModel):
    category: str
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in _ALLOWED_SPAM_CATEGORIES:
            raise ValueError(f"category must be one of: {', '.join(sorted(_ALLOWED_SPAM_CATEGORIES))}")
        return cleaned


class SpamReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    call_record_id: str
    category: str
    description: str | None
    created_at: datetime


class SpamReportList(BaseModel):
    items: list[SpamReportRead]
    total: int


class SpamReportList(BaseModel):
    items: list[SpamReportRead]
    total: int


class CallRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    phone_number: str | None
    call_at: datetime
    duration_seconds: int | None
    direction: Direction
    is_private_number: bool
    is_spam: bool
    notes: str | None
    created_at: datetime
    updated_at: datetime
    spam_reports: list[SpamReportRead] = Field(default_factory=list)


class CallRecordList(BaseModel):
    items: list[CallRecordRead]
    total: int
