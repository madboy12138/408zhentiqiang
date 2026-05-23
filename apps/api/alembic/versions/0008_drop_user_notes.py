"""Drop user_notes table to align with notes-removed product scope.

Revision ID: 0008_drop_user_notes
Revises: 0007_exam_schedules
Create Date: 2026-05-23
"""

from alembic import op
import sqlalchemy as sa


revision = "0008_drop_user_notes"
down_revision = "0007_exam_schedules"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_user_notes_point_id", table_name="user_notes")
    op.drop_index("ix_user_notes_exam_code", table_name="user_notes")
    op.drop_index("ix_user_notes_user_id", table_name="user_notes")
    op.drop_index("ix_user_notes_id", table_name="user_notes")
    op.drop_table("user_notes")


def downgrade() -> None:
    op.create_table(
        "user_notes",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exam_code", sa.String(length=16), nullable=False, server_default=""),
        sa.Column("point_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("content_markdown", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "exam_code", "point_id", name="uq_user_notes_user_exam_point"),
    )
    op.create_index("ix_user_notes_id", "user_notes", ["id"], unique=False)
    op.create_index("ix_user_notes_user_id", "user_notes", ["user_id"], unique=False)
    op.create_index("ix_user_notes_exam_code", "user_notes", ["exam_code"], unique=False)
    op.create_index("ix_user_notes_point_id", "user_notes", ["point_id"], unique=False)
