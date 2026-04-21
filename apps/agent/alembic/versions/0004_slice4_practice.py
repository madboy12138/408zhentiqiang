"""slice 4 plan driven practice

Revision ID: 0004_slice4_practice
Revises: 0003_slice3_onboarding_llm
Create Date: 2026-04-22 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0004_slice4_practice"
down_revision = "0003_slice3_onboarding_llm"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

OLD_THREADS_KIND = "kind in ('home', 'inline')"
NEW_THREADS_KIND = "kind IN ('home','inline','practice')"
OLD_LA_TYPE = (
    "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
    "'plan_adoption')"
)
NEW_LA_TYPE = (
    "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
    "'plan_adoption','practice_session')"
)
OLD_LA_REF_TYPE = (
    "ref_type IN ('watch_session','practice_session','question_attempt','review_session',"
    "'review_attempt','concept_explanation','diagnostic_test','self_assessment','plan_task')"
)
NEW_LA_REF_TYPE = (
    "ref_type IN ('watch_session','practice_session','question_attempt','review_session',"
    "'review_attempt','concept_explanation','diagnostic_test','self_assessment','plan_task','study_plan')"
)


def _replace_check(table_name: str, constraint_name: str, sql: str) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        return
    op.drop_constraint(constraint_name, table_name, schema="kaoyan_agent", type_="check")
    op.create_check_constraint(constraint_name, table_name, sql, schema="kaoyan_agent")


def upgrade() -> None:
    op.create_table(
        "practice_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "thread_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "plan_task_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.plan_tasks.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("section", sa.String(length=16), nullable=False),
        sa.Column("mode", sa.String(length=16), server_default="study", nullable=False),
        sa.Column("total_questions", sa.Integer(), server_default="10", nullable=False),
        sa.Column("correct_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_time_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("strategy_json", JSONB_TYPE, nullable=False),
        sa.Column("status", sa.String(length=16), server_default="in_progress", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('in_progress','finished','abandoned')", name="ck_ps_status"),
        sa.CheckConstraint("mode IN ('study','test')", name="ck_ps_mode"),
        sa.CheckConstraint("total_questions BETWEEN 1 AND 50", name="ck_ps_total"),
        sa.CheckConstraint("correct_count BETWEEN 0 AND total_questions", name="ck_ps_correct"),
        sa.UniqueConstraint("thread_id", name="uq_ps_thread"),
        schema="kaoyan_agent",
    )
    op.create_index("idx_ps_user_started", "practice_sessions", ["user_id", "started_at"], schema="kaoyan_agent")
    op.create_index("idx_ps_plan_task", "practice_sessions", ["plan_task_id"], schema="kaoyan_agent")
    op.create_index(
        "uq_ps_user_plan_task_in_progress",
        "practice_sessions",
        ["user_id", "plan_task_id"],
        unique=True,
        schema="kaoyan_agent",
        postgresql_where=sa.text("status = 'in_progress' AND plan_task_id IS NOT NULL"),
        sqlite_where=sa.text("status = 'in_progress' AND plan_task_id IS NOT NULL"),
    )

    op.create_table(
        "question_attempts",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "session_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.practice_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_uid", sa.String(length=64), sa.ForeignKey("public.questions.question_uid"), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("card_id", sa.Uuid(), nullable=False),
        sa.Column("user_answer", JSONB_TYPE, nullable=False),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column("time_spent_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("session_id", "question_uid", name="uq_qa_session_question"),
        sa.UniqueConstraint("session_id", "sequence_number", name="uq_qa_session_sequence"),
        sa.UniqueConstraint("card_id", name="uq_qa_card"),
        schema="kaoyan_agent",
    )
    op.create_index("idx_qa_user_submitted", "question_attempts", ["user_id", "submitted_at"], schema="kaoyan_agent")

    _replace_check("threads", "ck_threads_kind", NEW_THREADS_KIND)
    _replace_check("learning_activities", "ck_learning_activities_type", NEW_LA_TYPE)
    _replace_check("learning_activities", "ck_learning_activities_ref_type", NEW_LA_REF_TYPE)

    op.execute(
        sa.text(
            """
            UPDATE kaoyan_agent.learning_activities
            SET ref_type = 'study_plan'
            WHERE type = 'plan_adoption' AND ref_type = 'plan_task'
            """
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            """
            UPDATE kaoyan_agent.learning_activities
            SET ref_type = 'plan_task'
            WHERE type = 'plan_adoption' AND ref_type = 'study_plan'
            """
        )
    )
    _replace_check("learning_activities", "ck_learning_activities_ref_type", OLD_LA_REF_TYPE)
    _replace_check("learning_activities", "ck_learning_activities_type", OLD_LA_TYPE)
    _replace_check("threads", "ck_threads_kind", OLD_THREADS_KIND)

    op.drop_index("idx_qa_user_submitted", table_name="question_attempts", schema="kaoyan_agent")
    op.drop_table("question_attempts", schema="kaoyan_agent")
    op.drop_index("uq_ps_user_plan_task_in_progress", table_name="practice_sessions", schema="kaoyan_agent")
    op.drop_index("idx_ps_plan_task", table_name="practice_sessions", schema="kaoyan_agent")
    op.drop_index("idx_ps_user_started", table_name="practice_sessions", schema="kaoyan_agent")
    op.drop_table("practice_sessions", schema="kaoyan_agent")
