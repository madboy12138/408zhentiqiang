"""mock exam plan bridge

Revision ID: 0012_mock_exam_plan_bridge
Revises: 0011_deferred_events
Create Date: 2026-04-25 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "0012_mock_exam_plan_bridge"
down_revision = "0011_deferred_events"
branch_labels = None
depends_on = None


OLD_TASK_TYPE = "task_type IN ('lecture','practice','review','diagnostic')"
NEW_TASK_TYPE = "task_type IN ('lecture','practice','review','diagnostic','mock_exam')"
OLD_LA_TYPE = (
    "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
    "'plan_adoption','practice_session','review_session')"
)
NEW_LA_TYPE = (
    "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
    "'plan_adoption','practice_session','review_session','mock_exam_session')"
)


def _replace_check(table_name: str, constraint_name: str, sql: str) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        return
    op.drop_constraint(constraint_name, table_name, schema="kaoyan_agent", type_="check")
    op.create_check_constraint(constraint_name, table_name, sql, schema="kaoyan_agent")


def upgrade() -> None:
    op.add_column("plan_tasks", sa.Column("exam_code", sa.String(length=16), nullable=True), schema="kaoyan_agent")
    op.add_column("plan_tasks", sa.Column("mock_exam_year", sa.Integer(), nullable=True), schema="kaoyan_agent")
    _replace_check("plan_tasks", "ck_tasks_type", NEW_TASK_TYPE)
    _replace_check("learning_activities", "ck_learning_activities_type", NEW_LA_TYPE)


def downgrade() -> None:
    _replace_check("learning_activities", "ck_learning_activities_type", OLD_LA_TYPE)
    _replace_check("plan_tasks", "ck_tasks_type", OLD_TASK_TYPE)
    op.drop_column("plan_tasks", "mock_exam_year", schema="kaoyan_agent")
    op.drop_column("plan_tasks", "exam_code", schema="kaoyan_agent")
