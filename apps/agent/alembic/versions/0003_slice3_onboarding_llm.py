"""slice 3 onboarding llm

Revision ID: 0003_slice3_onboarding_llm
Revises: 0002_slice2_card_round_trip
Create Date: 2026-04-22 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0003_slice3_onboarding_llm"
down_revision = "0002_slice2_card_round_trip"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

OLD_LA_TYPE = "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment')"
NEW_LA_TYPE = (
    "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
    "'plan_adoption')"
)
OLD_LA_REF_TYPE = (
    "ref_type IN ('watch_session','practice_session','question_attempt','review_session',"
    "'review_attempt','concept_explanation','diagnostic_test','self_assessment')"
)
NEW_LA_REF_TYPE = (
    "ref_type IN ('watch_session','practice_session','question_attempt','review_session',"
    "'review_attempt','concept_explanation','diagnostic_test','self_assessment','plan_task')"
)


def _replace_learning_activity_checks(type_sql: str, ref_type_sql: str) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        return

    op.drop_constraint("ck_learning_activities_type", "learning_activities", schema="kaoyan_agent", type_="check")
    op.drop_constraint("ck_learning_activities_ref_type", "learning_activities", schema="kaoyan_agent", type_="check")
    op.create_check_constraint(
        "ck_learning_activities_type",
        "learning_activities",
        type_sql,
        schema="kaoyan_agent",
    )
    op.create_check_constraint(
        "ck_learning_activities_ref_type",
        "learning_activities",
        ref_type_sql,
        schema="kaoyan_agent",
    )


def upgrade() -> None:
    op.create_table(
        "diagnostic_tests",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("level", sa.String(length=16), server_default="basic", nullable=False),
        sa.Column(
            "parent_test_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.diagnostic_tests.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("question_count", sa.Integer(), server_default="8", nullable=False),
        sa.Column("score", sa.Numeric(5, 2), nullable=True),
        sa.Column("stats_json", JSONB_TYPE, nullable=True),
        sa.CheckConstraint("level IN ('basic','deep')", name="ck_diag_level"),
        sa.CheckConstraint(
            "(level = 'basic' AND parent_test_id IS NULL) OR "
            "(level = 'deep' AND parent_test_id IS NOT NULL)",
            name="ck_diag_level_parent",
        ),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_diag_tests_user_started",
        "diagnostic_tests",
        ["user_id", "started_at"],
        schema="kaoyan_agent",
    )

    op.create_table(
        "diagnostic_answers",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "test_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.diagnostic_tests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("question_uid", sa.String(length=64), sa.ForeignKey("public.questions.question_uid"), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("user_answer", JSONB_TYPE, nullable=False),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column("time_spent_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("test_id", "question_uid", name="uq_diag_ans_test_question"),
        sa.UniqueConstraint("test_id", "sequence_number", name="uq_diag_ans_test_sequence"),
        schema="kaoyan_agent",
    )

    op.create_table(
        "study_plans",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("FALSE"), nullable=False),
        sa.Column("manual_override", sa.Boolean(), server_default=sa.text("FALSE"), nullable=False),
        sa.Column("override_reason", sa.Text(), nullable=True),
        sa.Column("generation_context_json", JSONB_TYPE, nullable=True),
        sa.CheckConstraint("valid_to >= valid_from", name="ck_plans_valid_range"),
        schema="kaoyan_agent",
    )
    op.create_index(
        "uq_plans_user_active",
        "study_plans",
        ["user_id"],
        unique=True,
        schema="kaoyan_agent",
        postgresql_where=sa.text("is_active = TRUE"),
        sqlite_where=sa.text("is_active = 1"),
    )
    op.create_index("idx_plans_user_validfrom", "study_plans", ["user_id", "valid_from"], schema="kaoyan_agent")

    op.create_table(
        "plan_tasks",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("plan_id", sa.Uuid(), sa.ForeignKey("kaoyan_agent.study_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("section", sa.String(length=16), nullable=False),
        sa.Column("task_type", sa.String(length=16), nullable=False),
        sa.Column("task_source", sa.String(length=16), server_default="auto", nullable=False),
        sa.Column("source", sa.String(length=32), nullable=True),
        sa.Column("ref_json", JSONB_TYPE, nullable=True),
        sa.Column("point_ids", JSONB_TYPE, nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("narrative", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("skipped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("manual_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rolled_to_date", sa.Date(), nullable=True),
        sa.Column("rolled_from_task_id", sa.Uuid(), sa.ForeignKey("kaoyan_agent.plan_tasks.id"), nullable=True),
        sa.Column("rolled_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("task_type IN ('lecture','practice','review','diagnostic')", name="ck_tasks_type"),
        sa.CheckConstraint("task_source IN ('auto','manual','rollover','ad_hoc')", name="ck_tasks_source"),
        sa.CheckConstraint("rolled_count BETWEEN 0 AND 3", name="ck_tasks_rolled_count"),
        sa.CheckConstraint("NOT (completed_at IS NOT NULL AND skipped_at IS NOT NULL)", name="ck_tasks_not_both_states"),
        schema="kaoyan_agent",
    )
    op.create_index("idx_tasks_user_date", "plan_tasks", ["user_id", "date"], schema="kaoyan_agent")
    op.create_index("idx_tasks_plan", "plan_tasks", ["plan_id"], schema="kaoyan_agent")

    op.create_table(
        "user_knowledge_states",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("point_id", sa.String(length=64), nullable=False),
        sa.Column("mastery_score", sa.Numeric(4, 3), server_default="0.000", nullable=False),
        sa.Column("confidence", sa.Numeric(4, 3), server_default="0.500", nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("mastery_score BETWEEN 0 AND 1", name="ck_uks_mastery"),
        sa.CheckConstraint("confidence BETWEEN 0 AND 1", name="ck_uks_confidence"),
        sa.UniqueConstraint("user_id", "point_id", name="uq_uks_user_point"),
        schema="kaoyan_agent",
    )
    op.create_index("idx_uks_user_mastery", "user_knowledge_states", ["user_id", "mastery_score"], schema="kaoyan_agent")

    op.create_table(
        "user_activity_streaks",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("current_streak_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("longest_streak_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_active_date", sa.Date(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("current_streak_days >= 0", name="ck_streaks_current"),
        sa.CheckConstraint("longest_streak_days >= 0", name="ck_streaks_longest"),
        schema="kaoyan_agent",
    )

    op.create_table(
        "plan_generations",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "diagnostic_test_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.diagnostic_tests.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("provider", sa.String(length=32), server_default="deepseek", nullable=False),
        sa.Column("model", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("request_json", JSONB_TYPE, nullable=True),
        sa.Column("response_json", JSONB_TYPE, nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status IN ('pending','succeeded','failed')", name="ck_plan_generations_status"),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_plan_generations_user_created",
        "plan_generations",
        ["user_id", "created_at"],
        schema="kaoyan_agent",
    )

    _replace_learning_activity_checks(NEW_LA_TYPE, NEW_LA_REF_TYPE)


def downgrade() -> None:
    _replace_learning_activity_checks(OLD_LA_TYPE, OLD_LA_REF_TYPE)

    op.drop_index("idx_plan_generations_user_created", table_name="plan_generations", schema="kaoyan_agent")
    op.drop_table("plan_generations", schema="kaoyan_agent")
    op.drop_table("user_activity_streaks", schema="kaoyan_agent")
    op.drop_index("idx_uks_user_mastery", table_name="user_knowledge_states", schema="kaoyan_agent")
    op.drop_table("user_knowledge_states", schema="kaoyan_agent")
    op.drop_index("idx_tasks_plan", table_name="plan_tasks", schema="kaoyan_agent")
    op.drop_index("idx_tasks_user_date", table_name="plan_tasks", schema="kaoyan_agent")
    op.drop_table("plan_tasks", schema="kaoyan_agent")
    op.drop_index("idx_plans_user_validfrom", table_name="study_plans", schema="kaoyan_agent")
    op.drop_index("uq_plans_user_active", table_name="study_plans", schema="kaoyan_agent")
    op.drop_table("study_plans", schema="kaoyan_agent")
    op.drop_table("diagnostic_answers", schema="kaoyan_agent")
    op.drop_index("idx_diag_tests_user_started", table_name="diagnostic_tests", schema="kaoyan_agent")
    op.drop_table("diagnostic_tests", schema="kaoyan_agent")
