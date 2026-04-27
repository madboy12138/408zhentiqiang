"""add plan adjustment candidates

Revision ID: 0015_plan_adjustment_candidates
Revises: 0014_onboarding_meta
Create Date: 2026-04-27 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0015_plan_adjustment_candidates"
down_revision = "0014_onboarding_meta"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "plan_adjustment_candidates",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("source_ref_type", sa.String(length=32), nullable=False),
        sa.Column("source_ref_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload_json", JSONB_TYPE, server_default=sa.text("'{}'"), nullable=False),
        sa.Column(
            "adopted_plan_task_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.plan_tasks.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("adopted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending','adopted','dismissed','expired')",
            name="ck_plan_adjustment_candidates_status",
        ),
        sa.UniqueConstraint(
            "user_id",
            "kind",
            "source",
            "source_ref_type",
            "source_ref_id",
            name="uq_plan_adjustment_candidate_source_ref",
        ),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_plan_adjustment_candidates_user_status_target",
        "plan_adjustment_candidates",
        ["user_id", "status", "target_date"],
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_plan_adjustment_candidates_expires_at",
        "plan_adjustment_candidates",
        ["expires_at"],
        schema="kaoyan_agent",
    )


def downgrade() -> None:
    op.drop_index(
        "idx_plan_adjustment_candidates_expires_at",
        table_name="plan_adjustment_candidates",
        schema="kaoyan_agent",
    )
    op.drop_index(
        "idx_plan_adjustment_candidates_user_status_target",
        table_name="plan_adjustment_candidates",
        schema="kaoyan_agent",
    )
    op.drop_table("plan_adjustment_candidates", schema="kaoyan_agent")
