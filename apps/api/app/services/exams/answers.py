from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExamSessionAnswer, User
from app.services.exam_serializers import now_utc, serialize_exam_answer
from app.services.service_errors import ConflictError, ValidationError
from app.services.subjective_grading_service import queue_subjective_grading_for_session
from .lifecycle import finalize_session
from .shared import normalize_choice_option_keys, resolve_session_item_or_404, resolve_session_or_404


def save_exam_answer(
    db: Session,
    *,
    user: User,
    session_id: int,
    question_uid: str,
    selected_option: str,
    subjective_answer: str,
    is_marked: bool,
) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status != "in_progress":
        raise ConflictError("考试已结束，不能继续作答")

    _item, question = resolve_session_item_or_404(db, session, question_uid)
    normalized_option = str(selected_option or "").strip().upper()
    normalized_subjective_answer = str(subjective_answer or "").strip()

    if question.type == "choice":
        if normalized_option:
            option_keys = normalize_choice_option_keys(question)
            if normalized_option not in option_keys:
                raise ValidationError("选项无效")
        normalized_subjective_answer = ""
    else:
        normalized_option = ""
        if len(normalized_subjective_answer) > 5000:
            raise ValidationError("主观题答案不能超过 5000 个字符")

    answer = db.scalar(
        select(ExamSessionAnswer).where(
            ExamSessionAnswer.session_id == session.id,
            ExamSessionAnswer.question_uid == question_uid,
        )
    )
    if not answer:
        answer = ExamSessionAnswer(session_id=session.id, question_uid=question_uid)

    answer.selected_option = normalized_option
    answer.subjective_answer = normalized_subjective_answer
    answer.is_marked = bool(is_marked)
    answer.saved_at = now_utc()
    answer.is_correct = None
    answer.score_awarded = 0
    answer.subjective_grading_status = "not_applicable"
    answer.subjective_grading_summary = ""
    answer.subjective_grading_result = {}
    answer.subjective_graded_at = None
    answer.subjective_grading_error = ""
    db.add(answer)
    db.commit()
    db.refresh(answer)

    return {"message": "ok", "savedAt": answer.saved_at, "answer": serialize_exam_answer(answer)}


def submit_exam_session_payload(db: Session, *, user: User, session_id: int) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status == "submitted":
        queue_subjective_grading_for_session(session.id)
        return {"message": "submitted", "sessionId": session.id, "status": session.status}
    if session.status == "expired":
        queue_subjective_grading_for_session(session.id)
        return {"message": "expired", "sessionId": session.id, "status": session.status}

    session = finalize_session(db, session, status="submitted")
    queue_subjective_grading_for_session(session.id)
    return {"message": "submitted", "sessionId": session.id, "status": session.status}
