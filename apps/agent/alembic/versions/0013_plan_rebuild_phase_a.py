"""plan rebuild phase a

Revision ID: 0013_plan_rebuild_phase_a
Revises: 0012_mock_exam_plan_bridge
Create Date: 2026-04-25 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "0013_plan_rebuild_phase_a"
down_revision = "0012_mock_exam_plan_bridge"
branch_labels = None
depends_on = None


TASK_STATUS_CHECK = "status IN ('pending','in_progress','done','skipped','rolled_over')"
LEARNING_MODE_CHECK = "learning_mode IS NULL OR learning_mode IN ('sequential','parallel')"
PRIMARY_SUBJECT_CHECK = "primary_subject IS NULL OR primary_subject IN ('DS','CO','OS','CN')"


def _create_check(table_name: str, constraint_name: str, sql: str) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        return
    op.create_check_constraint(constraint_name, table_name, sql, schema="kaoyan_agent")


def _drop_check(table_name: str, constraint_name: str) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        return
    op.drop_constraint(constraint_name, table_name, schema="kaoyan_agent", type_="check")


def upgrade() -> None:
    op.add_column(
        "plan_tasks",
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        schema="kaoyan_agent",
    )
    _create_check("plan_tasks", "ck_tasks_status", TASK_STATUS_CHECK)

    op.add_column(
        "user_profile",
        sa.Column("daily_minutes_weekday", sa.Integer(), nullable=True),
        schema="kaoyan_agent",
    )
    op.add_column(
        "user_profile",
        sa.Column("daily_minutes_weekend", sa.Integer(), nullable=True),
        schema="kaoyan_agent",
    )
    op.add_column(
        "user_profile",
        sa.Column("learning_mode", sa.String(length=16), nullable=True),
        schema="kaoyan_agent",
    )
    op.add_column(
        "user_profile",
        sa.Column("primary_subject", sa.String(length=16), nullable=True),
        schema="kaoyan_agent",
    )
    op.add_column("user_profile", sa.Column("exam_year", sa.Integer(), nullable=True), schema="kaoyan_agent")
    op.add_column(
        "user_profile",
        sa.Column("plan_autopilot_adopted_at", sa.DateTime(timezone=True), nullable=True),
        schema="kaoyan_agent",
    )
    _create_check("user_profile", "ck_user_profile_learning_mode", LEARNING_MODE_CHECK)
    _create_check("user_profile", "ck_user_profile_primary_subject", PRIMARY_SUBJECT_CHECK)


def downgrade() -> None:
    _drop_check("user_profile", "ck_user_profile_primary_subject")
    _drop_check("user_profile", "ck_user_profile_learning_mode")
    op.drop_column("user_profile", "plan_autopilot_adopted_at", schema="kaoyan_agent")
    op.drop_column("user_profile", "exam_year", schema="kaoyan_agent")
    op.drop_column("user_profile", "primary_subject", schema="kaoyan_agent")
    op.drop_column("user_profile", "learning_mode", schema="kaoyan_agent")
    op.drop_column("user_profile", "daily_minutes_weekend", schema="kaoyan_agent")
    op.drop_column("user_profile", "daily_minutes_weekday", schema="kaoyan_agent")

    _drop_check("plan_tasks", "ck_tasks_status")
    op.drop_column("plan_tasks", "status", schema="kaoyan_agent")
