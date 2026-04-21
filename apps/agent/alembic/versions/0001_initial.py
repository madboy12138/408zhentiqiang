"""initial agent schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-04-22 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(sa.text("CREATE SCHEMA IF NOT EXISTS kaoyan_agent"))

    op.create_table(
        "threads",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("parent_thread_id", sa.Uuid(), sa.ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=True),
        sa.Column("last_event_seq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("kind in ('home', 'inline')", name="ck_threads_kind"),
        schema="kaoyan_agent",
    )
    op.create_index("idx_threads_user_kind", "threads", ["user_id", "kind"], schema="kaoyan_agent")
    op.create_index(
        "uq_threads_home_user",
        "threads",
        ["user_id"],
        unique=True,
        schema="kaoyan_agent",
        postgresql_where=sa.text("kind = 'home'"),
    )

    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("thread_id", sa.Uuid(), sa.ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        schema="kaoyan_agent",
    )
    op.create_index("idx_messages_thread_created", "messages", ["thread_id", "created_at"], schema="kaoyan_agent")

    op.create_table(
        "thread_events",
        sa.Column("thread_id", sa.Uuid(), sa.ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("message_id", sa.Uuid(), sa.ForeignKey("kaoyan_agent.messages.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_name", sa.String(length=64), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("thread_id", "seq", name="pk_thread_events"),
        schema="kaoyan_agent",
    )
    op.create_index("idx_thread_events_message", "thread_events", ["message_id"], schema="kaoyan_agent")


def downgrade() -> None:
    op.drop_index("idx_thread_events_message", table_name="thread_events", schema="kaoyan_agent")
    op.drop_table("thread_events", schema="kaoyan_agent")
    op.drop_index("idx_messages_thread_created", table_name="messages", schema="kaoyan_agent")
    op.drop_table("messages", schema="kaoyan_agent")
    op.drop_index("uq_threads_home_user", table_name="threads", schema="kaoyan_agent")
    op.drop_index("idx_threads_user_kind", table_name="threads", schema="kaoyan_agent")
    op.drop_table("threads", schema="kaoyan_agent")
