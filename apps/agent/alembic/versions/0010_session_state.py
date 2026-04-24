"""add session state table

Revision ID: 0010_session_state
Revises: 0009_user_profile
Create Date: 2026-04-24 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0010_session_state"
down_revision = "0009_user_profile"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "session_state",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "thread_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("card_id", sa.Uuid(), nullable=True),
        sa.Column("state_key", sa.String(length=64), nullable=False),
        sa.Column("state_payload", JSONB_TYPE, server_default=sa.text("'{}'"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cleared_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_session_state_user_key",
        "session_state",
        ["user_id", "state_key"],
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_session_state_active",
        "session_state",
        ["user_id", "state_key"],
        unique=True,
        schema="kaoyan_agent",
        postgresql_where=sa.text("cleared_at IS NULL"),
        sqlite_where=sa.text("cleared_at IS NULL"),
    )
    op.create_index(
        "idx_session_state_expires_at",
        "session_state",
        ["expires_at"],
        schema="kaoyan_agent",
        postgresql_where=sa.text("expires_at IS NOT NULL"),
        sqlite_where=sa.text("expires_at IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("idx_session_state_expires_at", table_name="session_state", schema="kaoyan_agent")
    op.drop_index("idx_session_state_active", table_name="session_state", schema="kaoyan_agent")
    op.drop_index("idx_session_state_user_key", table_name="session_state", schema="kaoyan_agent")
    op.drop_table("session_state", schema="kaoyan_agent")
