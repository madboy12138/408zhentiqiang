"""slice 7 daily retrospective

Revision ID: 0006_slice7_retrospective
Revises: 0005_slice5_review
Create Date: 2026-04-22 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0006_slice7_retrospective"
down_revision = "0005_slice5_review"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "daily_retrospectives",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("total_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("activity_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("plan_completion_rate", sa.Float(), server_default="0", nullable=False),
        sa.Column("evidence_json", JSONB_TYPE, server_default=sa.text("'{}'"), nullable=False),
        sa.Column("alignment_breakdown_json", JSONB_TYPE, server_default=sa.text("'{}'"), nullable=False),
        sa.Column("mastery_delta_json", JSONB_TYPE, server_default=sa.text("'{}'"), nullable=False),
        sa.Column("wrong_book_delta_json", JSONB_TYPE, server_default=sa.text("'{}'"), nullable=False),
        sa.Column("streak_snapshot_json", JSONB_TYPE, server_default=sa.text("'{}'"), nullable=False),
        sa.Column("plan_tasks_snapshot_json", JSONB_TYPE, server_default=sa.text("'[]'"), nullable=False),
        sa.Column("agent_summary_json", JSONB_TYPE, nullable=True),
        sa.Column("next_day_suggestions_json", JSONB_TYPE, nullable=True),
        sa.Column("user_reflection_text", sa.Text(), nullable=True),
        sa.Column("next_plan_generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_plan_tasks_added", sa.Integer(), server_default="0", nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('pending','active','completed','failed')", name="ck_retros_status"),
        sa.CheckConstraint("0 <= plan_completion_rate AND plan_completion_rate <= 1", name="ck_retros_rate"),
        sa.UniqueConstraint("user_id", "local_date", name="uq_retros_user_date"),
        schema="kaoyan_agent",
    )
    op.create_index("idx_retros_user_date", "daily_retrospectives", ["user_id", "local_date"], schema="kaoyan_agent")


def downgrade() -> None:
    op.drop_index("idx_retros_user_date", table_name="daily_retrospectives", schema="kaoyan_agent")
    op.drop_table("daily_retrospectives", schema="kaoyan_agent")
