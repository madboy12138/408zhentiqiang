"""add user profile table

Revision ID: 0009_user_profile
Revises: 0008_origin_persona_version
Create Date: 2026-04-24 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0009_user_profile"
down_revision = "0008_origin_persona_version"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "user_profile",
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("public.users.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("coach_persona", sa.String(length=16), nullable=True),
        sa.Column(
            "self_assessment_history",
            JSONB_TYPE,
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column(
            "onboarding_status",
            sa.String(length=32),
            server_default="not_started",
            nullable=False,
        ),
        sa.Column("onboarding_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "coach_persona IS NULL OR coach_persona IN ('gentle','sparring','balanced')",
            name="ck_user_profile_coach_persona",
        ),
        sa.CheckConstraint(
            "onboarding_status IN ('not_started','in_progress','completed','skipped')",
            name="ck_user_profile_onboarding_status",
        ),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_user_profile_onboarding_status",
        "user_profile",
        ["onboarding_status"],
        schema="kaoyan_agent",
    )


def downgrade() -> None:
    op.drop_index("idx_user_profile_onboarding_status", table_name="user_profile", schema="kaoyan_agent")
    op.drop_table("user_profile", schema="kaoyan_agent")
