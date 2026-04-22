"""slice 5 wrong book review

Revision ID: 0005_slice5_review
Revises: 0004_slice4_practice
Create Date: 2026-04-22 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0005_slice5_review"
down_revision = "0004_slice4_practice"
branch_labels = None
depends_on = None


JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

OLD_THREADS_KIND = "kind IN ('home','inline','practice')"
NEW_THREADS_KIND = "kind IN ('home','inline','practice','review')"
OLD_LA_TYPE = (
    "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
    "'plan_adoption','practice_session')"
)
NEW_LA_TYPE = (
    "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
    "'plan_adoption','practice_session','review_session')"
)


def _replace_check(table_name: str, constraint_name: str, sql: str) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        return
    op.drop_constraint(constraint_name, table_name, schema="kaoyan_agent", type_="check")
    op.create_check_constraint(constraint_name, table_name, sql, schema="kaoyan_agent")


def _backfill_next_review_at() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute(
            sa.text(
                """
                UPDATE wrong_book_items
                SET next_review_at = datetime(COALESCE(last_triggered_at, CURRENT_TIMESTAMP), '+1 day')
                WHERE next_review_at IS NULL
                """
            )
        )
        return

    op.execute(
        sa.text(
            """
            UPDATE public.wrong_book_items
            SET next_review_at = COALESCE(last_triggered_at, now()) + INTERVAL '1 day'
            WHERE next_review_at IS NULL
            """
        )
    )


def upgrade() -> None:
    op.add_column("wrong_book_items", sa.Column("next_review_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "wrong_book_items",
        sa.Column("consecutive_correct", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("wrong_book_items", sa.Column("review_count", sa.Integer(), server_default="0", nullable=False))
    op.add_column(
        "wrong_book_items",
        sa.Column("mastered", sa.Boolean(), server_default=sa.text("FALSE"), nullable=False),
    )
    op.add_column(
        "wrong_book_items",
        sa.Column("manual_mastered", sa.Boolean(), server_default=sa.text("FALSE"), nullable=False),
    )
    op.add_column(
        "wrong_book_items",
        sa.Column("manual_flag", sa.Boolean(), server_default=sa.text("FALSE"), nullable=False),
    )
    op.add_column("wrong_book_items", sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True))
    _backfill_next_review_at()

    op.create_table(
        "review_sessions",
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
        sa.Column("mode", sa.String(length=16), server_default="study", nullable=False),
        sa.Column("total_questions", sa.Integer(), server_default="10", nullable=False),
        sa.Column("correct_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_time_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("strategy_json", JSONB_TYPE, nullable=False),
        sa.Column("status", sa.String(length=16), server_default="in_progress", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('in_progress','finished','abandoned')", name="ck_rs_status"),
        sa.CheckConstraint("mode IN ('study','test')", name="ck_rs_mode"),
        sa.CheckConstraint("total_questions BETWEEN 1 AND 50", name="ck_rs_total"),
        sa.CheckConstraint("correct_count BETWEEN 0 AND total_questions", name="ck_rs_correct"),
        sa.UniqueConstraint("thread_id", name="uq_rs_thread"),
        schema="kaoyan_agent",
    )
    op.create_index("idx_rs_user_started", "review_sessions", ["user_id", "started_at"], schema="kaoyan_agent")
    op.create_index("idx_rs_plan_task", "review_sessions", ["plan_task_id"], schema="kaoyan_agent")
    op.create_index(
        "uq_rs_user_in_progress",
        "review_sessions",
        ["user_id"],
        unique=True,
        schema="kaoyan_agent",
        postgresql_where=sa.text("status = 'in_progress'"),
        sqlite_where=sa.text("status = 'in_progress'"),
    )

    op.create_table(
        "review_attempts",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "session_id",
            sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.review_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "wrong_book_item_id",
            sa.Integer(),
            sa.ForeignKey("public.wrong_book_items.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("question_uid", sa.String(length=64), sa.ForeignKey("public.questions.question_uid"), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("card_id", sa.Uuid(), nullable=False),
        sa.Column("user_answer", JSONB_TYPE, nullable=False),
        sa.Column("previous_answer_snapshot", JSONB_TYPE, nullable=True),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column("mastered_after", sa.Boolean(), server_default=sa.text("FALSE"), nullable=False),
        sa.Column("time_spent_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("session_id", "wrong_book_item_id", name="uq_ra_session_item"),
        sa.UniqueConstraint("session_id", "sequence_number", name="uq_ra_session_sequence"),
        sa.UniqueConstraint("card_id", name="uq_ra_card"),
        schema="kaoyan_agent",
    )
    op.create_index("idx_ra_user_submitted", "review_attempts", ["user_id", "submitted_at"], schema="kaoyan_agent")

    _replace_check("threads", "ck_threads_kind", NEW_THREADS_KIND)
    _replace_check("learning_activities", "ck_learning_activities_type", NEW_LA_TYPE)


def downgrade() -> None:
    _replace_check("learning_activities", "ck_learning_activities_type", OLD_LA_TYPE)
    _replace_check("threads", "ck_threads_kind", OLD_THREADS_KIND)

    op.drop_index("idx_ra_user_submitted", table_name="review_attempts", schema="kaoyan_agent")
    op.drop_table("review_attempts", schema="kaoyan_agent")
    op.drop_index("uq_rs_user_in_progress", table_name="review_sessions", schema="kaoyan_agent")
    op.drop_index("idx_rs_plan_task", table_name="review_sessions", schema="kaoyan_agent")
    op.drop_index("idx_rs_user_started", table_name="review_sessions", schema="kaoyan_agent")
    op.drop_table("review_sessions", schema="kaoyan_agent")

    op.drop_column("wrong_book_items", "removed_at")
    op.drop_column("wrong_book_items", "manual_flag")
    op.drop_column("wrong_book_items", "manual_mastered")
    op.drop_column("wrong_book_items", "mastered")
    op.drop_column("wrong_book_items", "review_count")
    op.drop_column("wrong_book_items", "consecutive_correct")
    op.drop_column("wrong_book_items", "next_review_at")
