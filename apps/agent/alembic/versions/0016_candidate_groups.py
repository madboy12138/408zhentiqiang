"""add plan adjustment candidate groups

Revision ID: 0016_candidate_groups
Revises: 0015_plan_adjustment_candidates
Create Date: 2026-04-27 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "0016_candidate_groups"
down_revision = "0015_plan_adjustment_candidates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "plan_adjustment_candidates",
        sa.Column(
            "parent_candidate_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.plan_adjustment_candidates.id", ondelete="SET NULL"),
            nullable=True,
        ),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_plan_adjustment_candidates_parent",
        "plan_adjustment_candidates",
        ["parent_candidate_id"],
        schema="kaoyan_agent",
    )


def downgrade() -> None:
    op.drop_index(
        "idx_plan_adjustment_candidates_parent",
        table_name="plan_adjustment_candidates",
        schema="kaoyan_agent",
    )
    op.drop_column("plan_adjustment_candidates", "parent_candidate_id", schema="kaoyan_agent")
