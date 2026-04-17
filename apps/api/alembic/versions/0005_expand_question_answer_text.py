"""Expand question answer column to text.

Revision ID: 0005_expand_question_answer_text
Revises: 0004_scoring_metadata_layer
Create Date: 2026-04-17
"""

from alembic import op
import sqlalchemy as sa


revision = "0005_expand_question_answer_text"
down_revision = "0004_scoring_metadata_layer"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "questions",
        "answer",
        existing_type=sa.String(length=32),
        type_=sa.Text(),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "questions",
        "answer",
        existing_type=sa.Text(),
        type_=sa.String(length=32),
        existing_nullable=False,
    )
