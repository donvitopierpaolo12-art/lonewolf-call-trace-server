"""FASE 2: initial schema (call_records, spam_reports, blocked_numbers)

Revision ID: 0001
Revises:
Create Date: 2026-12-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "call_records",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("owner_id", sa.String(length=64), nullable=False),
        sa.Column("phone_number", sa.String(length=20), nullable=True),
        sa.Column("call_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("direction", sa.Enum("incoming", "outgoing", "missed", name="direction", native_enum=False), nullable=False),
        sa.Column("is_private_number", sa.Boolean(), nullable=False),
        sa.Column("is_spam", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("spam_report_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_call_records_owner_id", "call_records", ["owner_id"])
    op.create_index("ix_call_records_phone_number", "call_records", ["phone_number"])
    op.create_index("ix_call_records_is_spam", "call_records", ["is_spam"])
    op.create_table(
        "spam_reports",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("call_record_id", sa.String(length=32), sa.ForeignKey("call_records.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_id", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_spam_reports_call_record_id", "spam_reports", ["call_record_id"])
    op.create_index("ix_spam_reports_owner_id", "spam_reports", ["owner_id"])
    op.create_table(
        "blocked_numbers",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("owner_id", sa.String(length=64), nullable=False),
        sa.Column("phone_number", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("owner_id", "phone_number", name="uq_blocked_owner_number"),
    )
    op.create_index("ix_blocked_numbers_owner_id", "blocked_numbers", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_blocked_numbers_owner_id", table_name="blocked_numbers")
    op.drop_table("blocked_numbers")
    op.drop_index("ix_spam_reports_owner_id", table_name="spam_reports")
    op.drop_index("ix_spam_reports_call_record_id", table_name="spam_reports")
    op.drop_table("spam_reports")
    op.drop_index("ix_call_records_is_spam", table_name="call_records")
    op.drop_index("ix_call_records_phone_number", table_name="call_records")
    op.drop_index("ix_call_records_owner_id", table_name="call_records")
    op.drop_table("call_records")
