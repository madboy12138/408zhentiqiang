"""Realign apps/api schema with current ORM models.

Restores knowledge_guides (dropped by 0003 and never recreated in API chain) and
backfills wrong_book_items review fields that the API ORM expects but were only
ever added by the apps/agent migration chain.

Idempotent: skips tables/columns that already exist so DBs previously upgraded
through the agent chain pass through unchanged.

Revision ID: 0009_realign_api_with_models
Revises: 0008_user_kaoyan_agent_fields
Create Date: 2026-04-26
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0009_realign_api_with_models"
down_revision = "0008_user_kaoyan_agent_fields"
branch_labels = None
depends_on = None


WRONG_BOOK_REVIEW_COLUMNS = (
    ("next_review_at", lambda: sa.Column("next_review_at", sa.DateTime(timezone=True), nullable=True)),
    ("consecutive_correct", lambda: sa.Column("consecutive_correct", sa.Integer(), nullable=False, server_default="0")),
    ("review_count", lambda: sa.Column("review_count", sa.Integer(), nullable=False, server_default="0")),
    ("mastered", lambda: sa.Column("mastered", sa.Boolean(), nullable=False, server_default=sa.text("FALSE"))),
    ("manual_mastered", lambda: sa.Column("manual_mastered", sa.Boolean(), nullable=False, server_default=sa.text("FALSE"))),
    ("manual_flag", lambda: sa.Column("manual_flag", sa.Boolean(), nullable=False, server_default=sa.text("FALSE"))),
    ("removed_at", lambda: sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True)),
)


def _inspector():
    return sa.inspect(op.get_bind())


def _has_table(name: str) -> bool:
    return _inspector().has_table(name)


def _existing_columns(table: str) -> set[str]:
    if not _has_table(table):
        return set()
    return {column["name"] for column in _inspector().get_columns(table)}


def upgrade() -> None:
    if not _has_table("knowledge_guides"):
        op.create_table(
            "knowledge_guides",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("guide_uid", sa.String(length=64), nullable=False),
            sa.Column("exam_code", sa.String(length=16), nullable=False),
            sa.Column("kind", sa.String(length=16), nullable=False),
            sa.Column("section", sa.String(length=32), nullable=False),
            sa.Column("chapter_number", sa.String(length=32), nullable=False),
            sa.Column("point_id", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("content_markdown", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "exam_code", "kind", "section", "chapter_number", "point_id",
                name="uq_knowledge_guides_target",
            ),
        )
        op.create_index("ix_knowledge_guides_id", "knowledge_guides", ["id"], unique=False)
        op.create_index("ix_knowledge_guides_guide_uid", "knowledge_guides", ["guide_uid"], unique=True)
        op.create_index("ix_knowledge_guides_exam_code", "knowledge_guides", ["exam_code"], unique=False)
        op.create_index("ix_knowledge_guides_kind", "knowledge_guides", ["kind"], unique=False)
        op.create_index("ix_knowledge_guides_section", "knowledge_guides", ["section"], unique=False)
        op.create_index("ix_knowledge_guides_chapter_number", "knowledge_guides", ["chapter_number"], unique=False)
        op.create_index("ix_knowledge_guides_point_id", "knowledge_guides", ["point_id"], unique=False)

    existing = _existing_columns("wrong_book_items")
    if existing:
        for column_name, factory in WRONG_BOOK_REVIEW_COLUMNS:
            if column_name not in existing:
                op.add_column("wrong_book_items", factory())


def downgrade() -> None:
    existing = _existing_columns("wrong_book_items")
    for column_name, _ in reversed(WRONG_BOOK_REVIEW_COLUMNS):
        if column_name in existing:
            op.drop_column("wrong_book_items", column_name)

    if _has_table("knowledge_guides"):
        for index_name in (
            "ix_knowledge_guides_point_id",
            "ix_knowledge_guides_chapter_number",
            "ix_knowledge_guides_section",
            "ix_knowledge_guides_kind",
            "ix_knowledge_guides_exam_code",
            "ix_knowledge_guides_guide_uid",
            "ix_knowledge_guides_id",
        ):
            op.drop_index(index_name, table_name="knowledge_guides")
        op.drop_table("knowledge_guides")
