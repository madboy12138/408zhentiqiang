from __future__ import annotations

from datetime import UTC

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.exam_subjective_attachment_storage import (
    remove_managed_exam_subjective_attachment,
    store_exam_subjective_attachment_bytes,
)
from app.core.exam_fields import answer_type_uses_formula_submission, answer_type_uses_option_selection
from app.models import ExamSessionAnswer, User
from app.services.exam_serializers import now_utc, serialize_exam_answer
from app.services.service_errors import ConflictError, ValidationError
from app.services.subjective_grading_service import queue_subjective_grading_for_session
from .lifecycle import abandon_session, finalize_session
from .shared import normalize_choice_option_keys, resolve_session_item_or_404, resolve_session_or_404

SUBJECTIVE_ANSWER_MODES = {"text", "image"}


def normalize_subjective_answer_mode(value: str | None) -> str:
    normalized = str(value or "text").strip().lower() or "text"
    if normalized not in SUBJECTIVE_ANSWER_MODES:
        raise ValidationError("主观题作答方式无效")
    return normalized


def clear_subjective_ocr_state(answer: ExamSessionAnswer, *, status: str = "not_applicable") -> None:
    answer.subjective_ocr_text = ""
    answer.subjective_ocr_status = status
    answer.subjective_ocr_warnings = []
    answer.subjective_ocr_error = ""
    answer.subjective_ocr_processed_at = None


def clear_subjective_grading_state(answer: ExamSessionAnswer, *, status: str = "not_applicable") -> None:
    answer.score_awarded = 0
    answer.subjective_grading_status = status
    answer.subjective_grading_summary = ""
    answer.subjective_grading_result = {}
    answer.subjective_graded_at = None
    answer.subjective_grading_error = ""


def save_exam_answer(
    db: Session,
    *,
    user: User,
    exam_code: str,
    session_id: int,
    question_uid: str,
    selected_option: str,
    subjective_answer: str,
    subjective_answer_mode: str = "text",
    is_marked: bool = False,
) -> dict:
    session = resolve_session_or_404(db, session_id, user, exam_code)
    if session.status != "in_progress":
        raise ConflictError("考试已结束，不能继续作答")

    _item, question = resolve_session_item_or_404(db, session, question_uid)
    normalized_option = str(selected_option or "").strip().upper()
    normalized_subjective_answer = str(subjective_answer or "").strip()
    normalized_subjective_answer_mode = "text"

    if answer_type_uses_option_selection(question.answer_type):
        if normalized_option:
            option_keys = normalize_choice_option_keys(question)
            if normalized_option not in option_keys:
                raise ValidationError("选项无效")
        normalized_subjective_answer = ""
    elif answer_type_uses_formula_submission(question.answer_type):
        normalized_option = ""
        normalized_subjective_answer_mode = "text"
        if len(normalized_subjective_answer) > 1000:
            raise ValidationError("填空题答案不能超过 1000 个字符")
    else:
        normalized_option = ""
        normalized_subjective_answer_mode = normalize_subjective_answer_mode(subjective_answer_mode)
        if normalized_subjective_answer_mode == "image":
            normalized_subjective_answer = ""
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

    previous_attachment = answer.subjective_answer_attachment if isinstance(answer.subjective_answer_attachment, dict) else {}
    answer.selected_option = normalized_option
    answer.subjective_answer = normalized_subjective_answer
    answer.subjective_answer_mode = normalized_subjective_answer_mode
    if answer_type_uses_option_selection(question.answer_type) or answer_type_uses_formula_submission(question.answer_type) or normalized_subjective_answer_mode == "text":
        answer.subjective_answer_attachment = {}
        clear_subjective_ocr_state(answer)
    elif not str((answer.subjective_answer_attachment or {}).get("url") or "").strip():
        clear_subjective_ocr_state(answer)
    else:
        clear_subjective_ocr_state(answer, status="pending")
    answer.is_marked = bool(is_marked)
    answer.saved_at = now_utc()
    answer.is_correct = None
    clear_subjective_grading_state(answer)
    db.add(answer)
    db.commit()
    db.refresh(answer)
    if answer_type_uses_option_selection(question.answer_type) or answer_type_uses_formula_submission(question.answer_type) or normalized_subjective_answer_mode == "text":
        remove_managed_exam_subjective_attachment(previous_attachment)

    return {"message": "ok", "savedAt": answer.saved_at, "answer": serialize_exam_answer(answer)}


def upload_exam_subjective_answer_image(
    db: Session,
    *,
    user: User,
    exam_code: str,
    session_id: int,
    question_uid: str,
    request_base_url: str,
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> dict:
    session = resolve_session_or_404(db, session_id, user, exam_code)
    if session.status != "in_progress":
        raise ConflictError("考试已结束，不能继续上传主观题作答图")

    _item, question = resolve_session_item_or_404(db, session, question_uid)
    if answer_type_uses_option_selection(question.answer_type) or answer_type_uses_formula_submission(question.answer_type):
        raise ValidationError("只有主观题支持上传作答图")

    try:
        saved_attachment = store_exam_subjective_attachment_bytes(
            user_id=int(user.id),
            session_id=int(session.id),
            question_uid=question_uid,
            request_base_url=request_base_url,
            filename=filename,
            content_type=content_type,
            content=content,
        )
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    answer = db.scalar(
        select(ExamSessionAnswer).where(
            ExamSessionAnswer.session_id == session.id,
            ExamSessionAnswer.question_uid == question_uid,
        )
    )
    if not answer:
        answer = ExamSessionAnswer(session_id=session.id, question_uid=question_uid)

    previous_attachment = answer.subjective_answer_attachment if isinstance(answer.subjective_answer_attachment, dict) else {}
    answer.subjective_answer_attachment = {
        "url": saved_attachment.url,
        "filename": saved_attachment.filename,
        "contentType": saved_attachment.content_type,
        "size": int(saved_attachment.size),
        "uploadedAt": now_utc().astimezone(UTC).isoformat().replace("+00:00", "Z"),
    }
    answer.saved_at = now_utc()
    answer.subjective_answer_mode = "image"
    answer.subjective_answer = ""
    clear_subjective_ocr_state(answer, status="pending")
    clear_subjective_grading_state(answer)
    db.add(answer)
    db.commit()
    db.refresh(answer)
    remove_managed_exam_subjective_attachment(previous_attachment)

    return {
        "message": "作答图片已保存，交卷后将自动识别并判分。",
        "attachment": answer.subjective_answer_attachment,
        "savedAt": answer.saved_at,
        "answer": serialize_exam_answer(answer),
    }


def retry_exam_subjective_answer_ocr(
    db: Session,
    *,
    user: User,
    exam_code: str,
    session_id: int,
    question_uid: str,
) -> dict:
    session = resolve_session_or_404(db, session_id, user, exam_code)
    if session.status not in {"submitted", "expired"}:
        raise ConflictError("只有交卷后的图片作答支持重新识别")

    _item, question = resolve_session_item_or_404(db, session, question_uid)
    if answer_type_uses_option_selection(question.answer_type) or answer_type_uses_formula_submission(question.answer_type):
        raise ValidationError("只有主观题支持重新识别")

    answer = db.scalar(
        select(ExamSessionAnswer).where(
            ExamSessionAnswer.session_id == session.id,
            ExamSessionAnswer.question_uid == question_uid,
        )
    )
    if not answer or answer.subjective_answer_mode != "image":
        raise ValidationError("本题没有可重新识别的图片作答")
    if not str((answer.subjective_answer_attachment or {}).get("url") or "").strip():
        raise ValidationError("本题没有可重新识别的图片作答")

    answer.subjective_answer = ""
    clear_subjective_ocr_state(answer, status="pending")
    clear_subjective_grading_state(answer, status="pending")
    answer.saved_at = now_utc()
    db.add(answer)
    db.commit()
    db.refresh(answer)
    queued = queue_subjective_grading_for_session(session.id)
    return {
        "message": "已重新加入图片识别与判分队列。",
        "queued": queued,
        "answer": serialize_exam_answer(answer),
    }


def abandon_exam_session_payload(db: Session, *, user: User, exam_code: str, session_id: int) -> dict:
    session = resolve_session_or_404(db, session_id, user, exam_code)
    if session.status == "abandoned":
        return {"message": "abandoned", "sessionId": session.id, "status": session.status}
    if session.status != "in_progress":
        raise ConflictError("考试已结束，不能放弃")

    session = abandon_session(db, session)
    return {"message": "abandoned", "sessionId": session.id, "status": session.status}


def submit_exam_session_payload(db: Session, *, user: User, exam_code: str, session_id: int) -> dict:
    session = resolve_session_or_404(db, session_id, user, exam_code)
    if session.status == "submitted":
        queue_subjective_grading_for_session(session.id)
        return {"message": "submitted", "sessionId": session.id, "status": session.status}
    if session.status == "expired":
        queue_subjective_grading_for_session(session.id)
        return {"message": "expired", "sessionId": session.id, "status": session.status}
    if session.status == "abandoned":
        raise ConflictError("考试已放弃，不能交卷")

    session = finalize_session(db, session, status="submitted")
    queue_subjective_grading_for_session(session.id)
    return {"message": "submitted", "sessionId": session.id, "status": session.status}
