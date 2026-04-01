from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExamSession, ExamSessionAnswer, ExamSessionItem, Question, User
from app.services.question_authoring import parse_grading_rubric
from app.services.service_errors import NotFoundError


@dataclass
class ExamSessionBundle:
    items: list[ExamSessionItem]
    answers: list[ExamSessionAnswer]
    questions: list[Question]
    answer_map: dict[str, ExamSessionAnswer]
    question_map: dict[str, Question]


def load_session_bundle(db: Session, session: ExamSession) -> ExamSessionBundle:
    items = db.scalars(
        select(ExamSessionItem).where(ExamSessionItem.session_id == session.id).order_by(ExamSessionItem.order_no.asc())
    ).all()
    answers = db.scalars(
        select(ExamSessionAnswer).where(ExamSessionAnswer.session_id == session.id).order_by(ExamSessionAnswer.id.asc())
    ).all()
    questions = db.scalars(select(Question).where(Question.question_uid.in_([item.question_uid for item in items]))).all()
    return ExamSessionBundle(
        items=items,
        answers=answers,
        questions=questions,
        answer_map={answer.question_uid: answer for answer in answers},
        question_map={question.question_uid: question for question in questions},
    )


def resolve_session_item_or_404(db: Session, session: ExamSession, question_uid: str) -> tuple[ExamSessionItem, Question]:
    item = db.scalar(
        select(ExamSessionItem).where(
            ExamSessionItem.session_id == session.id,
            ExamSessionItem.question_uid == question_uid,
        )
    )
    if not item:
        raise NotFoundError("考试题目不存在")

    question = db.scalar(select(Question).where(Question.question_uid == question_uid))
    if not question:
        raise NotFoundError("题目不存在")

    return item, question


def normalize_choice_option_keys(question: Question) -> set[str]:
    keys: set[str] = set()
    for option in question.options or []:
        key = str((option or {}).get("key") if isinstance(option, dict) else "").strip().upper()
        if key:
            keys.add(key)
    return keys


def score_question_item(question: Question) -> int:
    if question.type == "choice":
        return 2
    grading_rubric = parse_grading_rubric(question.grading_rubric or {}, default_status="published")
    return max(0, int(round(float(grading_rubric.get("totalScore") or 0))))


def resolve_session_or_404(db: Session, session_id: int, user: User) -> ExamSession:
    from .lifecycle import expire_session_if_needed

    session = db.scalar(select(ExamSession).where(ExamSession.id == session_id, ExamSession.user_id == user.id))
    if not session:
        raise NotFoundError("考试不存在")
    expire_session_if_needed(db, session)
    return session
