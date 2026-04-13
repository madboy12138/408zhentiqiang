"""Add subjective answer mode and OCR fields.

Revision ID: 0002_subjective_ocr
Revises: 0001_baseline_schema
Create Date: 2026-04-13 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0002_subjective_ocr"
down_revision = "0001_baseline_schema"
branch_labels = None
depends_on = None


TABLE_NAME = "exam_session_answers"


def _column_names() -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {column["name"] for column in inspector.get_columns(TABLE_NAME)}


def _add_non_nullable_column(name: str, column_type: sa.types.TypeEngine, default: str) -> None:
    op.add_column(TABLE_NAME, sa.Column(name, column_type, nullable=False, server_default=default))
    op.alter_column(TABLE_NAME, name, existing_type=column_type, nullable=False, server_default=None)


def upgrade() -> None:
    existing_columns = _column_names()

    if "subjective_answer_mode" not in existing_columns:
        _add_non_nullable_column("subjective_answer_mode", sa.String(length=16), "text")
    if "subjective_ocr_text" not in existing_columns:
        _add_non_nullable_column("subjective_ocr_text", sa.Text(), "")
    if "subjective_ocr_status" not in existing_columns:
        _add_non_nullable_column("subjective_ocr_status", sa.String(length=32), "not_applicable")
    if "subjective_ocr_warnings" not in existing_columns:
        _add_non_nullable_column("subjective_ocr_warnings", sa.JSON(), "[]")
    if "subjective_ocr_error" not in existing_columns:
        _add_non_nullable_column("subjective_ocr_error", sa.Text(), "")
    if "subjective_ocr_processed_at" not in existing_columns:
        op.add_column(TABLE_NAME, sa.Column("subjective_ocr_processed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    existing_columns = _column_names()
    for column_name in (
        "subjective_ocr_processed_at",
        "subjective_ocr_error",
        "subjective_ocr_warnings",
        "subjective_ocr_status",
        "subjective_ocr_text",
        "subjective_answer_mode",
    ):
        if column_name in existing_columns:
            op.drop_column(TABLE_NAME, column_name)
