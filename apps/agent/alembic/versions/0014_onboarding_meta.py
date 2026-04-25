"""onboarding meta column

Revision ID: 0014_onboarding_meta
Revises: 0013_plan_rebuild_phase_a
Create Date: 2026-04-25 19:00:00.000000

加 user_profile.onboarding_meta JSONB 列，存 B+ 重构后 FSM 的辅助状态：
- auto_filled_fields: list[str]   审计 LLM 兜底字段
- pending_propose: dict | None    暂存模糊 propose 池
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0014_onboarding_meta"
down_revision = "0013_plan_rebuild_phase_a"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.add_column(
        "user_profile",
        sa.Column(
            "onboarding_meta",
            JSONB_TYPE,
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        schema="kaoyan_agent",
    )


def downgrade() -> None:
    op.drop_column("user_profile", "onboarding_meta", schema="kaoyan_agent")
