from __future__ import annotations

from datetime import UTC

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.exam_subjective_attachment_storage import (
    remove_managed_exam_subjective_attachment,
    store_exam_subjective_attachment_bytes,
)
from app.models import ExamSessionAnswer, User
from app.services.exam_serializers import now_utc, serialize_exam_answer
from app.services.service_errors import ConflictError, ValidationError
from app.services.subjective_ocr_service import call_subjective_ocr_model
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


def upload_exam_subjective_answer_ocr(
    db: Session,
    *,
    user: User,
    session_id: int,
    question_uid: str,
    request_base_url: str,
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status != "in_progress":
        raise ConflictError("考试已结束，不能继续上传主观题作答图")

    _item, question = resolve_session_item_or_404(db, session, question_uid)
    if question.type != "subjective":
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

    try:
        ocr_result = call_subjective_ocr_model(
            image_bytes=content,
            mime_type=str(saved_attachment.content_type or "").lower() or "image/png",
            title=str(question.title or "").strip(),
            stem=str(question.stem or "").strip(),
        )
    except Exception:
        saved_attachment.path.unlink(missing_ok=True)
        raise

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
    db.add(answer)
    db.commit()
    db.refresh(answer)
    remove_managed_exam_subjective_attachment(previous_attachment)

    return {
        "message": "OCR 识别完成，可预览后决定是否回填。",
        "recognizedText": str(ocr_result.get("recognizedText") or "").strip(),
        "warnings": list(ocr_result.get("warnings") or []),
        "attachment": answer.subjective_answer_attachment,
        "savedAt": answer.saved_at,
    }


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
