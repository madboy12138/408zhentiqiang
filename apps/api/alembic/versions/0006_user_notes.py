"""Add user_notes table for per-pointId note documents.

Revision ID: 0006_user_notes
Revises: 0005_expand_question_answer_text
Create Date: 2026-04-21
"""

from alembic import op
import sqlalchemy as sa


revision = "0006_user_notes"
down_revision = "0005_expand_question_answer_text"
branch_labels = None
depends_on = None


def upgrade() -> None:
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


def downgrade() -> None:
    op.drop_index("ix_user_notes_point_id", table_name="user_notes")
    op.drop_index("ix_user_notes_exam_code", table_name="user_notes")
    op.drop_index("ix_user_notes_user_id", table_name="user_notes")
    op.drop_index("ix_user_notes_id", table_name="user_notes")
    op.drop_table("user_notes")
