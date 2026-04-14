"""Add explicit exam_code and exam-scoped question metadata.

Revision ID: 0003_exam_code_layer
Revises: 0002_subjective_ocr
Create Date: 2026-04-14 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0003_exam_code_layer"
down_revision = "0002_subjective_ocr"
branch_labels = None
depends_on = None


def _add_non_nullable_column(table_name: str, column: sa.Column, default) -> None:
    op.add_column(table_name, sa.Column(column.name, column.type, nullable=False, server_default=sa.text(f"'{default}'") if isinstance(default, str) else str(default)))
    op.alter_column(table_name, column.name, existing_type=column.type, nullable=False, server_default=None)


def _has_table(table_name: str) -> bool:
    inspector = sa.inspect(op.get_bind())
    return inspector.has_table(table_name)


def upgrade() -> None:
    _add_non_nullable_column("questions", sa.Column("exam_code", sa.String(length=16)), "408")
    _add_non_nullable_column("questions", sa.Column("answer_type", sa.String(length=32)), "single_choice")
    _add_non_nullable_column("questions", sa.Column("question_type", sa.String(length=32)), "choice")
    _add_non_nullable_column("questions", sa.Column("section", sa.String(length=32)), "ds")
    _add_non_nullable_column("questions", sa.Column("score", sa.Integer()), 0)
    op.execute(
        """
        UPDATE questions
        SET exam_code = '408',
            answer_type = CASE WHEN type = 'choice' THEN 'single_choice' ELSE 'structured_text' END,
            question_type = CASE WHEN type = 'choice' THEN 'choice' ELSE 'comprehensive' END,
            section = subject,
            score = CASE
                WHEN type = 'choice' THEN 2
                WHEN grading_rubric IS NOT NULL AND COALESCE(grading_rubric ->> 'totalScore', '') <> ''
                    THEN CAST(ROUND(CAST(grading_rubric ->> 'totalScore' AS numeric)) AS integer)
                ELSE 0
            END
        """
    )
    op.drop_constraint("uq_questions_year_question_id", "questions", type_="unique")
    op.create_unique_constraint("uq_questions_exam_year_question_id", "questions", ["exam_code", "year", "question_id"])
    op.create_index("ix_questions_exam_code", "questions", ["exam_code"], unique=False)
    op.create_index("ix_questions_section", "questions", ["section"], unique=False)
    op.drop_index("ix_questions_subject", table_name="questions")
    op.drop_column("questions", "type")
    op.drop_column("questions", "subject")

    if _has_table("knowledge_guides"):
        op.drop_table("knowledge_guides")

    _add_non_nullable_column("exam_sessions", sa.Column("exam_code", sa.String(length=16)), "408")
    op.create_index("ix_exam_sessions_exam_code", "exam_sessions", ["exam_code"], unique=False)

    _add_non_nullable_column("exam_session_items", sa.Column("section", sa.String(length=32)), "ds")
    _add_non_nullable_column("exam_session_items", sa.Column("answer_type", sa.String(length=32)), "single_choice")
    op.execute(
        """
        UPDATE exam_session_items
        SET section = subject,
            answer_type = CASE WHEN question_type = 'choice' THEN 'single_choice' ELSE 'structured_text' END,
            question_type = CASE WHEN question_type = 'choice' THEN 'choice' ELSE 'comprehensive' END
        """
    )
    op.drop_column("exam_session_items", "subject")

    _add_non_nullable_column("user_answer_submissions", sa.Column("exam_code", sa.String(length=16)), "408")
    op.create_index("ix_user_answer_submissions_exam_code", "user_answer_submissions", ["exam_code"], unique=False)
    op.execute(
        """
        UPDATE user_answer_submissions
        SET exam_code = '408',
            question_type = CASE WHEN question_type = 'choice' THEN 'choice' ELSE 'comprehensive' END
        """
    )

    _add_non_nullable_column("user_question_tags", sa.Column("exam_code", sa.String(length=16)), "408")
    op.create_index("ix_user_question_tags_exam_code", "user_question_tags", ["exam_code"], unique=False)

    _add_non_nullable_column("wrong_book_items", sa.Column("exam_code", sa.String(length=16)), "408")
    op.create_index("ix_wrong_book_items_exam_code", "wrong_book_items", ["exam_code"], unique=False)

    _add_non_nullable_column("comments", sa.Column("exam_code", sa.String(length=16)), "408")
    op.create_index("ix_comments_exam_code", "comments", ["exam_code"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_comments_exam_code", table_name="comments")
    op.drop_column("comments", "exam_code")

    op.drop_index("ix_wrong_book_items_exam_code", table_name="wrong_book_items")
    op.drop_column("wrong_book_items", "exam_code")

    op.drop_index("ix_user_question_tags_exam_code", table_name="user_question_tags")
    op.drop_column("user_question_tags", "exam_code")

    op.drop_index("ix_user_answer_submissions_exam_code", table_name="user_answer_submissions")
    op.drop_column("user_answer_submissions", "exam_code")

    op.add_column("exam_session_items", sa.Column("subject", sa.String(length=16), nullable=False, server_default="ds"))
    op.execute("UPDATE exam_session_items SET subject = section")
    op.drop_column("exam_session_items", "answer_type")
    op.drop_column("exam_session_items", "section")

    op.drop_index("ix_exam_sessions_exam_code", table_name="exam_sessions")
    op.drop_column("exam_sessions", "exam_code")

    if not _has_table("knowledge_guides"):
        op.create_table(
            "knowledge_guides",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("guide_uid", sa.String(length=64), nullable=False),
            sa.Column("kind", sa.String(length=16), nullable=False),
            sa.Column("subject", sa.String(length=16), nullable=False),
            sa.Column("chapter_number", sa.String(length=32), nullable=False),
            sa.Column("point_id", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("content_markdown", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("kind", "subject", "chapter_number", "point_id", name="uq_knowledge_guides_target"),
        )
        op.create_index("ix_knowledge_guides_chapter_number", "knowledge_guides", ["chapter_number"], unique=False)
        op.create_index("ix_knowledge_guides_guide_uid", "knowledge_guides", ["guide_uid"], unique=True)
        op.create_index("ix_knowledge_guides_id", "knowledge_guides", ["id"], unique=False)
        op.create_index("ix_knowledge_guides_kind", "knowledge_guides", ["kind"], unique=False)
        op.create_index("ix_knowledge_guides_point_id", "knowledge_guides", ["point_id"], unique=False)
        op.create_index("ix_knowledge_guides_subject", "knowledge_guides", ["subject"], unique=False)

    op.add_column("questions", sa.Column("type", sa.String(length=32), nullable=False, server_default="choice"))
    op.add_column("questions", sa.Column("subject", sa.String(length=16), nullable=False, server_default="ds"))
    op.execute(
        """
        UPDATE questions
        SET type = CASE WHEN answer_type = 'single_choice' THEN 'choice' ELSE 'subjective' END,
            subject = section
        """
    )
    op.drop_constraint("uq_questions_exam_year_question_id", "questions", type_="unique")
    op.create_unique_constraint("uq_questions_year_question_id", "questions", ["year", "question_id"])
    op.drop_index("ix_questions_section", table_name="questions")
    op.drop_index("ix_questions_exam_code", table_name="questions")
    op.drop_column("questions", "score")
    op.drop_column("questions", "section")
    op.drop_column("questions", "question_type")
    op.drop_column("questions", "answer_type")
    op.drop_column("questions", "exam_code")
    op.create_index("ix_questions_subject", "questions", ["subject"], unique=False)
