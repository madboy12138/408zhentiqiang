"""add plan generation mode

Revision ID: 0017_plan_generation_mode
Revises: 0016_candidate_groups
Create Date: 2026-04-27 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "0017_plan_generation_mode"
down_revision = "0016_candidate_groups"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "plan_generations",
        sa.Column("mode", sa.String(length=16), server_default="weekly", nullable=False),
        schema="kaoyan_agent",
    )
    op.create_check_constraint(
        "ck_plan_generations_mode",
        "plan_generations",
        "mode IN ('weekly','long_term')",
        schema="kaoyan_agent",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_plan_generations_mode",
        "plan_generations",
        type_="check",
        schema="kaoyan_agent",
    )
    op.drop_column("plan_generations", "mode", schema="kaoyan_agent")
