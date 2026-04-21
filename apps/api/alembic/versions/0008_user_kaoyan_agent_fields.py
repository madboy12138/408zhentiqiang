"""Add kaoyan-agent identity fields to public.users.

Revision ID: 0008_user_kaoyan_agent_fields
Revises: 0007_exam_schedules
Create Date: 2026-04-22
"""

from alembic import op
import sqlalchemy as sa


revision = "0008_user_kaoyan_agent_fields"
down_revision = "0007_exam_schedules"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("email", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "auth_mode",
            sa.String(length=16),
            nullable=False,
            server_default="password",
        ),
    )
    op.add_column(
        "users",
        sa.Column("local_uuid", sa.String(length=36), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "local_uuid")
    op.drop_column("users", "auth_mode")
    op.drop_column("users", "email")
