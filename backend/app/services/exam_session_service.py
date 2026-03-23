from __future__ import annotations

from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExamSession, ExamSessionAnswer, ExamSessionItem, Question, User
from app.services.exam_serializers import as_utc, now_utc, serialize_exam_answer, serialize_exam_item, serialize_exam_session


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


def resolve_session_or_404(db: Session, session_id: int, user: User) -> ExamSession:
    session = db.scalar(select(ExamSession).where(ExamSession.id == session_id, ExamSession.user_id == user.id))
    if not session:
        raise HTTPException(status_code=404, detail="考试不存在")
    expire_session_if_needed(db, session)
    return session


def resolve_session_item_or_404(db: Session, session: ExamSession, question_uid: str) -> tuple[ExamSessionItem, Question]:
    item = db.scalar(
        select(ExamSessionItem).where(
            ExamSessionItem.session_id == session.id,
            ExamSessionItem.question_uid == question_uid,
        )
    )
    if not item:
        raise HTTPException(status_code=404, detail="考试题目不存在")

    question = db.scalar(select(Question).where(Question.question_uid == question_uid))
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")

    return item, question


def normalize_choice_option_keys(question: Question) -> set[str]:
    keys: set[str] = set()
    for option in question.options or []:
        key = str((option or {}).get("key") if isinstance(option, dict) else "").strip().upper()
        if key:
            keys.add(key)
    return keys


def score_question_item(question: Question) -> int:
    return 2 if question.type == "choice" else 0


def finalize_session(db: Session, session: ExamSession, status: str = "submitted") -> ExamSession:
    bundle = load_session_bundle(db, session)
    objective_score = 0
    objective_total_score = 0

    for item in bundle.items:
        question = bundle.question_map.get(item.question_uid)
        if not question or question.type != "choice":
            continue

        objective_total_score += item.score
        answer = bundle.answer_map.get(item.question_uid)
        if not answer:
            continue

        is_correct = str(answer.selected_option or "").strip().upper() == str(question.answer or "").strip().upper()
        answer.is_correct = is_correct
        answer.score_awarded = item.score if is_correct else 0
        answer.saved_at = now_utc()
        db.add(answer)
        if is_correct:
            objective_score += item.score

    session.status = status
    session.submitted_at = now_utc()
    session.objective_score = objective_score
    session.objective_total_score = objective_total_score
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def expire_session_if_needed(db: Session, session: ExamSession) -> None:
    if session.status != "in_progress":
        return
    expires_at = as_utc(session.expires_at)
    if expires_at and expires_at > now_utc():
        return
    finalize_session(db, session, status="expired")


def expire_user_in_progress_sessions(db: Session, user_id: int) -> list[ExamSession]:
    sessions = db.scalars(
        select(ExamSession)
        .where(ExamSession.user_id == user_id, ExamSession.status == "in_progress")
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    ).all()
    for session in sessions:
        expire_session_if_needed(db, session)
    return sessions


def build_exam_detail_payload(db: Session, session: ExamSession) -> dict:
    bundle = load_session_bundle(db, session)
    return {
        "session": serialize_exam_session(session),
        "items": [serialize_exam_item(item, bundle.question_map.get(item.question_uid)) for item in bundle.items],
        "answers": [serialize_exam_answer(answer) for answer in bundle.answers],
        "serverNow": now_utc(),
    }
