"""add deferred event metadata

Revision ID: 0011_deferred_events
Revises: 0010_session_state
Create Date: 2026-04-24 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "0011_deferred_events"
down_revision = "0010_session_state"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "thread_events",
        sa.Column("payload_schema_version", sa.Integer(), nullable=True),
        schema="kaoyan_agent",
    )
    op.add_column(
        "thread_events",
        sa.Column("deferred_at", sa.DateTime(timezone=True), nullable=True),
        schema="kaoyan_agent",
    )
    op.add_column(
        "thread_events",
        sa.Column("deferred_reason", sa.String(length=128), nullable=True),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_thread_events_deferred_at",
        "thread_events",
        ["deferred_at"],
        schema="kaoyan_agent",
        postgresql_where=sa.text("deferred_at IS NOT NULL"),
        sqlite_where=sa.text("deferred_at IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("idx_thread_events_deferred_at", table_name="thread_events", schema="kaoyan_agent")
    op.drop_column("thread_events", "deferred_reason", schema="kaoyan_agent")
    op.drop_column("thread_events", "deferred_at", schema="kaoyan_agent")
    op.drop_column("thread_events", "payload_schema_version", schema="kaoyan_agent")
