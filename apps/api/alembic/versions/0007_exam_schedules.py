"""Add exam_schedules table for countdown feature.

Revision ID: 0007_exam_schedules
Revises: 0006_user_notes
Create Date: 2026-04-21
"""

from datetime import date

from alembic import op
import sqlalchemy as sa


revision = "0007_exam_schedules"
down_revision = "0006_user_notes"
branch_labels = None
depends_on = None


SEED_SCHEDULES = [
    {"exam_code": "408", "year": 2026, "exam_date": date(2026, 12, 20)},
    {"exam_code": "408", "year": 2027, "exam_date": date(2027, 12, 19)},
]


def upgrade() -> None:
    exam_schedules = op.create_table(
        "exam_schedules",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("exam_code", sa.String(length=16), nullable=False, server_default=""),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("exam_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("exam_code", "year", name="uq_exam_schedules_code_year"),
    )
    op.create_index("ix_exam_schedules_id", "exam_schedules", ["id"], unique=False)
    op.create_index("ix_exam_schedules_exam_code", "exam_schedules", ["exam_code"], unique=False)

    op.bulk_insert(exam_schedules, SEED_SCHEDULES)


def downgrade() -> None:
    op.drop_index("ix_exam_schedules_exam_code", table_name="exam_schedules")
    op.drop_index("ix_exam_schedules_id", table_name="exam_schedules")
    op.drop_table("exam_schedules")
