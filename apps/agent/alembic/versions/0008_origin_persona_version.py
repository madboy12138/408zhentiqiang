"""add message origin persona version fields

Revision ID: 0008_origin_persona_version
Revises: 0007_slice9_adhoc_learning
Create Date: 2026-04-24 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0008_origin_persona_version"
down_revision = "0007_slice9_adhoc_learning"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.add_column("messages", sa.Column("origin", JSONB_TYPE, nullable=True), schema="kaoyan_agent")
    op.add_column(
        "messages",
        sa.Column("coach_persona", sa.String(length=16), nullable=True),
        schema="kaoyan_agent",
    )
    op.add_column(
        "messages",
        sa.Column("previous_version_id", sa.Uuid(), nullable=True),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_messages_previous_version",
        "messages",
        ["previous_version_id"],
        schema="kaoyan_agent",
        postgresql_where=sa.text("previous_version_id IS NOT NULL"),
        sqlite_where=sa.text("previous_version_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("idx_messages_previous_version", table_name="messages", schema="kaoyan_agent")
    op.drop_column("messages", "previous_version_id", schema="kaoyan_agent")
    op.drop_column("messages", "coach_persona", schema="kaoyan_agent")
    op.drop_column("messages", "origin", schema="kaoyan_agent")
