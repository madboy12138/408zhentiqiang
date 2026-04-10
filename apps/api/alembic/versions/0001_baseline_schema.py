"""Baseline schema for PostgreSQL-backed runtime databases.

Revision ID: 0001_baseline_schema
Revises:
Create Date: 2026-04-02 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0001_baseline_schema"
down_revision = None
branch_labels = None
depends_on = None


CURRENT_TIMESTAMP = sa.text("CURRENT_TIMESTAMP")


def upgrade() -> None:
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
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kind", "subject", "chapter_number", "point_id", name="uq_knowledge_guides_target"),
    )
    op.create_index("ix_knowledge_guides_chapter_number", "knowledge_guides", ["chapter_number"], unique=False)
    op.create_index("ix_knowledge_guides_guide_uid", "knowledge_guides", ["guide_uid"], unique=True)
    op.create_index("ix_knowledge_guides_id", "knowledge_guides", ["id"], unique=False)
    op.create_index("ix_knowledge_guides_kind", "knowledge_guides", ["kind"], unique=False)
    op.create_index("ix_knowledge_guides_point_id", "knowledge_guides", ["point_id"], unique=False)
    op.create_index("ix_knowledge_guides_subject", "knowledge_guides", ["subject"], unique=False)

    op.create_table(
        "questions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("question_uid", sa.String(length=64), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("subject", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("stem", sa.Text(), nullable=False),
        sa.Column("analysis", sa.Text(), nullable=False),
        sa.Column("point_ids", sa.JSON(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("answer", sa.String(length=32), nullable=False),
        sa.Column("sub_questions", sa.JSON(), nullable=False),
        sa.Column("grading_rubric", sa.JSON(), nullable=False),
        sa.Column("grading_rubric_draft", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("year", "question_id", name="uq_questions_year_question_id"),
    )
    op.create_index("ix_questions_id", "questions", ["id"], unique=False)
    op.create_index("ix_questions_question_id", "questions", ["question_id"], unique=False)
    op.create_index("ix_questions_question_uid", "questions", ["question_uid"], unique=True)
    op.create_index("ix_questions_subject", "questions", ["subject"], unique=False)
    op.create_index("ix_questions_year", "questions", ["year"], unique=False)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("avatar", sa.String(length=512), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_account", "users", ["account"], unique=True)
    op.create_index("ix_users_id", "users", ["id"], unique=False)

    op.create_table(
        "comments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.String(length=64), nullable=False),
        sa.Column("question_uid", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.Column("content", sa.String(length=1000), nullable=False),
        sa.Column("likes_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(["parent_id"], ["comments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_comments_id", "comments", ["id"], unique=False)
    op.create_index("ix_comments_parent_id", "comments", ["parent_id"], unique=False)
    op.create_index("ix_comments_question_id", "comments", ["question_id"], unique=False)
    op.create_index("ix_comments_question_uid", "comments", ["question_uid"], unique=False)
    op.create_index("ix_comments_user_id", "comments", ["user_id"], unique=False)

    op.create_table(
        "comment_likes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("comment_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(["comment_id"], ["comments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("comment_id", "user_id", name="uq_comment_like_comment_user"),
    )
    op.create_index("ix_comment_likes_comment_id", "comment_likes", ["comment_id"], unique=False)
    op.create_index("ix_comment_likes_id", "comment_likes", ["id"], unique=False)
    op.create_index("ix_comment_likes_user_id", "comment_likes", ["user_id"], unique=False)

    op.create_table(
        "exam_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("standard_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("round_no", sa.Integer(), nullable=False),
        sa.Column("duration_source", sa.String(length=32), nullable=False),
        sa.Column("duration_version", sa.String(length=16), nullable=False),
        sa.Column("duration_snapshot", sa.JSON(), nullable=False),
        sa.Column("previous_session_id", sa.Integer(), nullable=True),
        sa.Column("completion_rate_snapshot", sa.Float(), nullable=True),
        sa.Column("final_accuracy_snapshot", sa.Float(), nullable=True),
        sa.Column("speed_ratio_snapshot", sa.Float(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("objective_score", sa.Integer(), nullable=False),
        sa.Column("objective_total_score", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_exam_sessions_id", "exam_sessions", ["id"], unique=False)
    op.create_index("ix_exam_sessions_status", "exam_sessions", ["status"], unique=False)
    op.create_index("ix_exam_sessions_user_id", "exam_sessions", ["user_id"], unique=False)
    op.create_index("ix_exam_sessions_year", "exam_sessions", ["year"], unique=False)

    op.create_table(
        "exam_session_answers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("question_uid", sa.String(length=64), nullable=False),
        sa.Column("selected_option", sa.String(length=32), nullable=False),
        sa.Column("subjective_answer", sa.Text(), nullable=False),
        sa.Column("subjective_answer_attachment", sa.JSON(), nullable=False),
        sa.Column("is_marked", sa.Boolean(), nullable=False),
        sa.Column("saved_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("score_awarded", sa.Integer(), nullable=False),
        sa.Column("subjective_grading_status", sa.String(length=32), nullable=False),
        sa.Column("subjective_grading_summary", sa.Text(), nullable=False),
        sa.Column("subjective_grading_result", sa.JSON(), nullable=False),
        sa.Column("subjective_graded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("subjective_grading_error", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["exam_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "question_uid", name="uq_exam_session_answer_session_question_uid"),
    )
    op.create_index("ix_exam_session_answers_id", "exam_session_answers", ["id"], unique=False)
    op.create_index("ix_exam_session_answers_question_uid", "exam_session_answers", ["question_uid"], unique=False)
    op.create_index("ix_exam_session_answers_session_id", "exam_session_answers", ["session_id"], unique=False)

    op.create_table(
        "exam_session_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("question_uid", sa.String(length=64), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("order_no", sa.Integer(), nullable=False),
        sa.Column("subject", sa.String(length=16), nullable=False),
        sa.Column("question_type", sa.String(length=32), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["exam_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "question_uid", name="uq_exam_session_item_session_question_uid"),
    )
    op.create_index("ix_exam_session_items_id", "exam_session_items", ["id"], unique=False)
    op.create_index("ix_exam_session_items_question_uid", "exam_session_items", ["question_uid"], unique=False)
    op.create_index("ix_exam_session_items_session_id", "exam_session_items", ["session_id"], unique=False)

    op.create_table(
        "user_answer_submissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("question_uid", sa.String(length=64), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("question_type", sa.String(length=32), nullable=False),
        sa.Column("selected_option", sa.String(length=32), nullable=False),
        sa.Column("subjective_answer", sa.Text(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_answer_submissions_id", "user_answer_submissions", ["id"], unique=False)
    op.create_index("ix_user_answer_submissions_question_id", "user_answer_submissions", ["question_id"], unique=False)
    op.create_index("ix_user_answer_submissions_question_uid", "user_answer_submissions", ["question_uid"], unique=False)
    op.create_index("ix_user_answer_submissions_user_id", "user_answer_submissions", ["user_id"], unique=False)
    op.create_index("ix_user_answer_submissions_year", "user_answer_submissions", ["year"], unique=False)

    op.create_table(
        "user_question_tags",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("question_uid", sa.String(length=64), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("tag", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "question_uid", name="uq_user_question_tag_user_question_uid"),
    )
    op.create_index("ix_user_question_tags_id", "user_question_tags", ["id"], unique=False)
    op.create_index("ix_user_question_tags_question_id", "user_question_tags", ["question_id"], unique=False)
    op.create_index("ix_user_question_tags_question_uid", "user_question_tags", ["question_uid"], unique=False)
    op.create_index("ix_user_question_tags_user_id", "user_question_tags", ["user_id"], unique=False)
    op.create_index("ix_user_question_tags_year", "user_question_tags", ["year"], unique=False)

    op.create_table(
        "wrong_book_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("question_uid", sa.String(length=64), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=CURRENT_TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "question_uid", name="uq_wrong_book_user_question_uid"),
    )
    op.create_index("ix_wrong_book_items_id", "wrong_book_items", ["id"], unique=False)
    op.create_index("ix_wrong_book_items_question_id", "wrong_book_items", ["question_id"], unique=False)
    op.create_index("ix_wrong_book_items_question_uid", "wrong_book_items", ["question_uid"], unique=False)
    op.create_index("ix_wrong_book_items_user_id", "wrong_book_items", ["user_id"], unique=False)
    op.create_index("ix_wrong_book_items_year", "wrong_book_items", ["year"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_wrong_book_items_year", table_name="wrong_book_items")
    op.drop_index("ix_wrong_book_items_user_id", table_name="wrong_book_items")
    op.drop_index("ix_wrong_book_items_question_uid", table_name="wrong_book_items")
    op.drop_index("ix_wrong_book_items_question_id", table_name="wrong_book_items")
    op.drop_index("ix_wrong_book_items_id", table_name="wrong_book_items")
    op.drop_table("wrong_book_items")

    op.drop_index("ix_user_question_tags_year", table_name="user_question_tags")
    op.drop_index("ix_user_question_tags_user_id", table_name="user_question_tags")
    op.drop_index("ix_user_question_tags_question_uid", table_name="user_question_tags")
    op.drop_index("ix_user_question_tags_question_id", table_name="user_question_tags")
    op.drop_index("ix_user_question_tags_id", table_name="user_question_tags")
    op.drop_table("user_question_tags")

    op.drop_index("ix_user_answer_submissions_year", table_name="user_answer_submissions")
    op.drop_index("ix_user_answer_submissions_user_id", table_name="user_answer_submissions")
    op.drop_index("ix_user_answer_submissions_question_uid", table_name="user_answer_submissions")
    op.drop_index("ix_user_answer_submissions_question_id", table_name="user_answer_submissions")
    op.drop_index("ix_user_answer_submissions_id", table_name="user_answer_submissions")
    op.drop_table("user_answer_submissions")

    op.drop_index("ix_exam_session_items_session_id", table_name="exam_session_items")
    op.drop_index("ix_exam_session_items_question_uid", table_name="exam_session_items")
    op.drop_index("ix_exam_session_items_id", table_name="exam_session_items")
    op.drop_table("exam_session_items")

    op.drop_index("ix_exam_session_answers_session_id", table_name="exam_session_answers")
    op.drop_index("ix_exam_session_answers_question_uid", table_name="exam_session_answers")
    op.drop_index("ix_exam_session_answers_id", table_name="exam_session_answers")
    op.drop_table("exam_session_answers")

    op.drop_index("ix_exam_sessions_year", table_name="exam_sessions")
    op.drop_index("ix_exam_sessions_user_id", table_name="exam_sessions")
    op.drop_index("ix_exam_sessions_status", table_name="exam_sessions")
    op.drop_index("ix_exam_sessions_id", table_name="exam_sessions")
    op.drop_table("exam_sessions")

    op.drop_index("ix_comment_likes_user_id", table_name="comment_likes")
    op.drop_index("ix_comment_likes_id", table_name="comment_likes")
    op.drop_index("ix_comment_likes_comment_id", table_name="comment_likes")
    op.drop_table("comment_likes")

    op.drop_index("ix_comments_user_id", table_name="comments")
    op.drop_index("ix_comments_question_uid", table_name="comments")
    op.drop_index("ix_comments_question_id", table_name="comments")
    op.drop_index("ix_comments_parent_id", table_name="comments")
    op.drop_index("ix_comments_id", table_name="comments")
    op.drop_table("comments")

    op.drop_index("ix_users_id", table_name="users")
    op.drop_index("ix_users_account", table_name="users")
    op.drop_table("users")

    op.drop_index("ix_questions_year", table_name="questions")
    op.drop_index("ix_questions_subject", table_name="questions")
    op.drop_index("ix_questions_question_uid", table_name="questions")
    op.drop_index("ix_questions_question_id", table_name="questions")
    op.drop_index("ix_questions_id", table_name="questions")
    op.drop_table("questions")

    op.drop_index("ix_knowledge_guides_subject", table_name="knowledge_guides")
    op.drop_index("ix_knowledge_guides_point_id", table_name="knowledge_guides")
    op.drop_index("ix_knowledge_guides_kind", table_name="knowledge_guides")
    op.drop_index("ix_knowledge_guides_id", table_name="knowledge_guides")
    op.drop_index("ix_knowledge_guides_guide_uid", table_name="knowledge_guides")
    op.drop_index("ix_knowledge_guides_chapter_number", table_name="knowledge_guides")
    op.drop_table("knowledge_guides")
