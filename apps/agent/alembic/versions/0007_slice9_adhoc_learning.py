"""slice 9 ad-hoc concept learning

Revision ID: 0007_slice9_adhoc_learning
Revises: 0006_slice7_retrospective
Create Date: 2026-04-22 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0007_slice9_adhoc_learning"
down_revision = "0006_slice7_retrospective"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.execute(
        """
        UPDATE kaoyan_agent.learning_activities
        SET alignment = 'ad_hoc_far'
        WHERE alignment NOT IN ('aligned','ad_hoc_nearby','ad_hoc_far')
        """
    )

    op.create_table(
        "ad_hoc_intents",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("thread_id", sa.Uuid(), sa.ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "source_message_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.messages.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("classified_type", sa.String(length=32), nullable=False),
        sa.Column("classified_confidence", sa.Float(), nullable=False),
        sa.Column("point_ids_detected", JSONB_TYPE, server_default=sa.text("'[]'"), nullable=False),
        sa.Column("alignment", sa.String(length=16), nullable=True),
        sa.Column("out_of_scope", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "classified_type IN ('learn_concept','practice_topic','watch_lecture',"
            "'switch_plan','clarify_question','off_topic','out_of_scope')",
            name="ck_ad_hoc_intents_type",
        ),
        sa.CheckConstraint("classified_confidence BETWEEN 0 AND 1", name="ck_ad_hoc_intents_conf"),
        sa.CheckConstraint(
            "alignment IS NULL OR alignment IN ('aligned','ad_hoc_nearby','ad_hoc_far')",
            name="ck_ad_hoc_intents_alignment",
        ),
        schema="kaoyan_agent",
    )
    op.create_index("idx_ahi_user_created", "ad_hoc_intents", ["user_id", "created_at"], schema="kaoyan_agent")
    op.create_index(
        "idx_ahi_user_alignment",
        "ad_hoc_intents",
        ["user_id", "alignment", "created_at"],
        schema="kaoyan_agent",
        postgresql_where=sa.text("alignment IS NOT NULL"),
        sqlite_where=sa.text("alignment IS NOT NULL"),
    )

    op.create_table(
        "concept_explanations",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("point_id", sa.String(length=64), nullable=False),
        sa.Column("point_name", sa.String(length=128), nullable=False),
        sa.Column("subject", sa.String(length=4), nullable=False),
        sa.Column("chapter", sa.String(length=64), nullable=True),
        sa.Column("explanation_md", sa.Text(), nullable=False),
        sa.Column("model", sa.String(length=32), server_default="deepseek-chat", nullable=False),
        sa.Column("prompt_version", sa.String(length=8), server_default="1.1", nullable=False),
        sa.Column("is_shared", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("subject IN ('DS','CO','OS','CN')", name="ck_concept_explanations_subject"),
        schema="kaoyan_agent",
    )
    op.create_index(
        "uq_ce_point_shared",
        "concept_explanations",
        ["point_id"],
        unique=True,
        schema="kaoyan_agent",
        postgresql_where=sa.text("is_shared = TRUE"),
        sqlite_where=sa.text("is_shared = 1"),
    )

    op.add_column(
        "learning_activities",
        sa.Column(
            "ad_hoc_intent_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.ad_hoc_intents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_la_ad_hoc_intent",
        "learning_activities",
        ["ad_hoc_intent_id"],
        schema="kaoyan_agent",
        postgresql_where=sa.text("ad_hoc_intent_id IS NOT NULL"),
        sqlite_where=sa.text("ad_hoc_intent_id IS NOT NULL"),
    )
    op.create_check_constraint(
        "ck_learning_activities_alignment",
        "learning_activities",
        "alignment IN ('aligned','ad_hoc_nearby','ad_hoc_far')",
        schema="kaoyan_agent",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_learning_activities_alignment",
        "learning_activities",
        schema="kaoyan_agent",
        type_="check",
    )
    op.drop_index("idx_la_ad_hoc_intent", table_name="learning_activities", schema="kaoyan_agent")
    op.drop_column("learning_activities", "ad_hoc_intent_id", schema="kaoyan_agent")
    op.drop_index("uq_ce_point_shared", table_name="concept_explanations", schema="kaoyan_agent")
    op.drop_table("concept_explanations", schema="kaoyan_agent")
    op.drop_index("idx_ahi_user_alignment", table_name="ad_hoc_intents", schema="kaoyan_agent")
    op.drop_index("idx_ahi_user_created", table_name="ad_hoc_intents", schema="kaoyan_agent")
    op.drop_table("ad_hoc_intents", schema="kaoyan_agent")
