"""slice 2 card round trip

Revision ID: 0002_slice2_card_round_trip
Revises: 0001_initial
Create Date: 2026-04-22 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0002_slice2_card_round_trip"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "idempotency_keys",
        sa.Column("key", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("response_json", JSONB_TYPE, nullable=False),
        sa.Column("status_code", sa.Integer(), server_default="200", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_idempotency_user_action",
        "idempotency_keys",
        ["user_id", "action"],
        schema="kaoyan_agent",
    )

    op.create_table(
        "self_assessments",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exam_code", sa.String(length=16), nullable=False),
        sa.Column("section", sa.String(length=16), nullable=False),
        sa.Column("self_level", sa.String(length=16), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("user_id", "exam_code", "section", name="uq_self_assess_user_section"),
        schema="kaoyan_agent",
    )
    op.create_index("ix_self_assessments_user_id", "self_assessments", ["user_id"], schema="kaoyan_agent")

    op.create_table(
        "learning_activities",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("ref_type", sa.String(length=32), nullable=False),
        sa.Column("ref_id", sa.Text(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("alignment", sa.String(length=16), server_default="aligned", nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment')",
            name="ck_learning_activities_type",
        ),
        sa.CheckConstraint(
            "ref_type IN ('watch_session','practice_session','question_attempt','review_session',"
            "'review_attempt','concept_explanation','diagnostic_test','self_assessment')",
            name="ck_learning_activities_ref_type",
        ),
        schema="kaoyan_agent",
    )
    op.create_index("ix_learning_activities_user_id", "learning_activities", ["user_id"], schema="kaoyan_agent")
    op.create_index(
        "idx_la_user_occurred",
        "learning_activities",
        ["user_id", "occurred_at"],
        schema="kaoyan_agent",
    )


def downgrade() -> None:
    op.drop_index("idx_la_user_occurred", table_name="learning_activities", schema="kaoyan_agent")
    op.drop_index("ix_learning_activities_user_id", table_name="learning_activities", schema="kaoyan_agent")
    op.drop_table("learning_activities", schema="kaoyan_agent")
    op.drop_index("ix_self_assessments_user_id", table_name="self_assessments", schema="kaoyan_agent")
    op.drop_table("self_assessments", schema="kaoyan_agent")
    op.drop_index("idx_idempotency_user_action", table_name="idempotency_keys", schema="kaoyan_agent")
    op.drop_table("idempotency_keys", schema="kaoyan_agent")
