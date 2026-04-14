from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.question_identity import generate_question_uid
from app.models import Question

from .markdown_codec import DEFAULT_QUESTION_SOURCE_ROOT, get_question_source_path, write_question_markdown_to_path


def build_question_row_from_model(question: Question) -> dict:
    return {
        "question_uid": question.question_uid,
        "exam_code": question.exam_code,
        "year": question.year,
        "question_id": question.question_id,
        "answer_type": question.answer_type,
        "question_type": question.question_type,
        "scorer_key": question.scorer_key,
        "rubric_template_key": question.rubric_template_key,
        "rubric_template_version": question.rubric_template_version,
        "result_view_key": question.result_view_key,
        "section": question.section,
        "score": question.score,
        "title": question.title,
        "stem": question.stem,
        "analysis": question.analysis,
        "point_ids": list(question.point_ids or []),
        "options": list(question.options or []),
        "answer": question.answer or "",
        "sub_questions": list(question.sub_questions or []),
        "grading_rubric": dict(question.grading_rubric or {}),
        "grading_rubric_draft": dict(question.grading_rubric_draft or {}),
    }


def upsert_question_row(db: Session, row: dict) -> tuple[str, Question]:
    question_uid = str(row.get("question_uid") or "").strip()

    if question_uid:
        existing = db.scalar(select(Question).where(Question.question_uid == question_uid))
        if not existing:
            raise ValueError("题目不存在")

        conflicting = db.scalar(
            select(Question).where(
                Question.exam_code == row["exam_code"],
                Question.year == row["year"],
                Question.question_id == row["question_id"],
                Question.question_uid != question_uid,
            )
        )
        if conflicting:
            raise ValueError("目标考试、年份和题号已被其他题目占用，请先调整编号。")

        existing.exam_code = row["exam_code"]
        existing.answer_type = row["answer_type"]
        existing.question_type = row["question_type"]
        existing.scorer_key = row["scorer_key"]
        existing.rubric_template_key = row["rubric_template_key"]
        existing.rubric_template_version = row["rubric_template_version"]
        existing.result_view_key = row["result_view_key"]
        existing.section = row["section"]
        existing.score = row["score"]
        existing.title = row["title"]
        existing.year = row["year"]
        existing.question_id = row["question_id"]
        existing.stem = row["stem"]
        existing.analysis = row["analysis"]
        existing.point_ids = row["point_ids"]
        existing.options = row["options"]
        existing.answer = row["answer"]
        existing.sub_questions = row["sub_questions"]
        existing.grading_rubric = row["grading_rubric"]
        existing.grading_rubric_draft = row["grading_rubric_draft"]
        db.add(existing)
        db.flush()
        return "updated", existing

    stmt = select(Question).where(
        Question.exam_code == row["exam_code"],
        Question.year == row["year"],
        Question.question_id == row["question_id"],
    )
    existing = db.scalar(stmt)
    if existing:
        raise ValueError("该考试下此编号已存在已发布题目，请先通过题库检索进入编辑。")

    question = Question(question_uid=generate_question_uid(), **row)
    db.add(question)
    db.flush()
    return "inserted", question


def update_question_row(
    db: Session,
    *,
    question_uid: str,
    row: dict,
    source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT,
) -> tuple[Question, dict]:
    existing = db.scalar(select(Question).where(Question.question_uid == question_uid))
    if not existing:
        raise ValueError("题目不存在")

    if (
        existing.exam_code != row["exam_code"]
        or existing.year != row["year"]
        or existing.question_id != row["question_id"]
    ):
        raise ValueError("题目编号不匹配，请通过当前题目的唯一标识继续编辑。")

    target_path = get_question_source_path(existing.exam_code, existing.year, existing.question_id, source_root=source_root)

    merged_row = {
        "question_uid": existing.question_uid,
        **row,
        "exam_code": existing.exam_code,
        "year": existing.year,
        "question_id": existing.question_id,
    }
    markdown = write_question_markdown_to_path(merged_row, target_path, overwrite=True)

    existing.answer_type = row["answer_type"]
    existing.question_type = row["question_type"]
    existing.scorer_key = row["scorer_key"]
    existing.rubric_template_key = row["rubric_template_key"]
    existing.rubric_template_version = row["rubric_template_version"]
    existing.result_view_key = row["result_view_key"]
    existing.section = row["section"]
    existing.score = row["score"]
    existing.title = row["title"]
    existing.stem = row["stem"]
    existing.analysis = row["analysis"]
    existing.point_ids = row["point_ids"]
    existing.options = row["options"]
    existing.answer = row["answer"]
    existing.sub_questions = row["sub_questions"]
    existing.grading_rubric = row["grading_rubric"]
    existing.grading_rubric_draft = row["grading_rubric_draft"]
    db.add(existing)
    db.flush()

    return existing, {
        "markdown": markdown,
    }


def serialize_question_row(row: dict) -> dict:
    return {
        "questionUid": row.get("question_uid") or row.get("questionUid") or "",
        "examCode": row["exam_code"],
        "year": row["year"],
        "questionId": row["question_id"],
        "answerType": row["answer_type"],
        "questionType": row["question_type"],
        "questionTypeCode": row["question_type"],
        "scorerKey": row.get("scorer_key") or "",
        "rubricTemplateKey": row.get("rubric_template_key") or "",
        "rubricVersion": row.get("rubric_template_version") or "",
        "resultViewKey": row.get("result_view_key") or "",
        "section": row["section"],
        "score": row["score"],
        "title": row["title"],
        "stem": row["stem"],
        "analysis": row["analysis"],
        "pointIds": row["point_ids"],
        "options": row["options"],
        "answer": row["answer"],
        "subQuestions": row["sub_questions"],
        "gradingRubric": row["grading_rubric"],
        "gradingRubricDraft": row.get("grading_rubric_draft") or {},
    }
