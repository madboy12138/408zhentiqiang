"""Add scoring metadata tables and question scoring fields.

Revision ID: 0004_scoring_metadata_layer
Revises: 0003_exam_code_layer
Create Date: 2026-04-14
"""

from alembic import op
import sqlalchemy as sa


revision = "0004_scoring_metadata_layer"
down_revision = "0003_exam_code_layer"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "question_type_definitions",
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=128), nullable=False),
        sa.Column("allowed_answer_types", sa.JSON(), nullable=False),
        sa.Column("default_scorer_key", sa.String(length=64), nullable=False),
        sa.Column("default_result_view_key", sa.String(length=64), nullable=False),
        sa.Column("rubric_required", sa.Boolean(), nullable=False),
        sa.Column("extension_schema", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("code"),
    )
    op.create_table(
        "rubric_templates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("template_key", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("base_schema", sa.JSON(), nullable=False),
        sa.Column("extension_schema", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("template_key", "version", name="uq_rubric_templates_key_version"),
    )
    op.create_index("ix_rubric_templates_template_key", "rubric_templates", ["template_key"], unique=False)
    op.create_table(
        "exam_question_type_bindings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("exam_code", sa.String(length=16), nullable=False),
        sa.Column("section_code", sa.String(length=32), nullable=False),
        sa.Column("question_type_code", sa.String(length=64), nullable=False),
        sa.Column("scorer_key", sa.String(length=64), nullable=False),
        sa.Column("rubric_template_key", sa.String(length=64), nullable=False),
        sa.Column("rubric_template_version", sa.String(length=32), nullable=False),
        sa.Column("result_view_key", sa.String(length=64), nullable=False),
        sa.Column("overrides", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("exam_code", "section_code", "question_type_code", name="uq_exam_question_type_bindings_scope"),
    )
    op.create_index("ix_exam_question_type_bindings_exam_code", "exam_question_type_bindings", ["exam_code"], unique=False)
    op.create_index("ix_exam_question_type_bindings_section_code", "exam_question_type_bindings", ["section_code"], unique=False)
    op.create_index("ix_exam_question_type_bindings_question_type_code", "exam_question_type_bindings", ["question_type_code"], unique=False)

    op.add_column("questions", sa.Column("scorer_key", sa.String(length=64), nullable=False, server_default=""))
    op.add_column("questions", sa.Column("rubric_template_key", sa.String(length=64), nullable=False, server_default=""))
    op.add_column("questions", sa.Column("rubric_template_version", sa.String(length=32), nullable=False, server_default=""))
    op.add_column("questions", sa.Column("result_view_key", sa.String(length=64), nullable=False, server_default=""))

    op.execute(
        """
        UPDATE questions
        SET
          scorer_key = CASE
            WHEN question_type = 'essay' THEN 'essay'
            WHEN answer_type = 'single_choice' OR answer_type = 'multiple_choice' THEN 'rule_based_objective'
            ELSE 'subjective_rubric'
          END,
          rubric_template_key = CASE
            WHEN question_type = 'essay' THEN 'essay_rubric'
            WHEN answer_type = 'single_choice' OR answer_type = 'multiple_choice' THEN ''
            ELSE 'subjective_rubric'
          END,
          rubric_template_version = CASE
            WHEN question_type = 'essay' THEN 'v1'
            WHEN answer_type = 'single_choice' OR answer_type = 'multiple_choice' THEN ''
            ELSE 'v1'
          END,
          result_view_key = CASE
            WHEN question_type = 'essay' THEN 'essay'
            WHEN answer_type = 'single_choice' OR answer_type = 'multiple_choice' THEN 'choice'
            ELSE 'subjective'
          END
        """
    )

    op.alter_column("questions", "scorer_key", server_default=None)
    op.alter_column("questions", "rubric_template_key", server_default=None)
    op.alter_column("questions", "rubric_template_version", server_default=None)
    op.alter_column("questions", "result_view_key", server_default=None)


def downgrade() -> None:
    op.drop_column("questions", "result_view_key")
    op.drop_column("questions", "rubric_template_version")
    op.drop_column("questions", "rubric_template_key")
    op.drop_column("questions", "scorer_key")

    op.drop_index("ix_exam_question_type_bindings_question_type_code", table_name="exam_question_type_bindings")
    op.drop_index("ix_exam_question_type_bindings_section_code", table_name="exam_question_type_bindings")
    op.drop_index("ix_exam_question_type_bindings_exam_code", table_name="exam_question_type_bindings")
    op.drop_table("exam_question_type_bindings")

    op.drop_index("ix_rubric_templates_template_key", table_name="rubric_templates")
    op.drop_table("rubric_templates")
    op.drop_table("question_type_definitions")
