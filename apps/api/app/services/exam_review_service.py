"""模考结果页与复盘页服务。

这里把已结束考试整理成结果页和复盘页需要的 payload，并根据复盘 scope
筛选题目范围。核心区别是：结果页看全量总结，复盘页看可复盘集合。
"""

from __future__ import annotations

from collections import defaultdict
import time

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.exam_fields import answer_type_uses_immediate_scoring, answer_type_uses_text_submission
from app.models import ExamSession, User
from app.services.exam_serializers import (
    build_reference_answer,
    get_section_label,
    normalize_subjective_answer_attachment,
    normalize_subjective_ocr_warnings,
    now_utc,
    serialize_exam_review_item,
    serialize_exam_session,
)
from app.services.exams import load_session_bundle, resolve_session_or_404
from app.services.exam_streams import publish_exam_session_event
from app.services.subjective_grading_service import queue_subjective_grading_for_session
from app.services.service_errors import ConflictError, ValidationError


ALLOWED_REVIEW_SCOPES = {"reviewable", "all", "wrong_only"}
SQLITE_LOCK_RETRY_ATTEMPTS = 6
SQLITE_LOCK_RETRY_BASE_DELAY_SECONDS = 0.5


def is_sqlite_lock_error(error: Exception) -> bool:
    return "database is locked" in str(error).lower()


def normalize_review_scope(scope: str | None) -> str:
    """归一化复盘范围，默认 reviewable。"""
    normalized_scope = str(scope or "").strip() or "reviewable"
    if normalized_scope not in ALLOWED_REVIEW_SCOPES:
        raise ValidationError("复盘视图无效")
    return normalized_scope


def get_reviewable_exam_items(
    db: Session,
    session: ExamSession,
    scope: str = "reviewable",
) -> tuple[list[dict], dict]:
    normalized_scope = normalize_review_scope(scope)
    bundle = load_session_bundle(db, session)

    payload_items: list[dict] = []
    for item in bundle.items:
        question = bundle.question_map.get(item.question_uid)
        if not question:
            continue

        answer = bundle.answer_map.get(item.question_uid)
        include_item = True

        if answer_type_uses_immediate_scoring(question.answer_type):
            # 客观题在 reviewable / wrong_only 下都只看“做错或未答”的题；
            # all 才会把整张卷子完整放出来。
            is_correct = bool(answer and answer.is_correct)
            if normalized_scope in {"wrong_only", "reviewable"}:
                include_item = not is_correct
        elif normalized_scope == "wrong_only":
            # 主观题没有自动判错语义，因此 wrong_only 视图不展示主观题。
            include_item = False

        if include_item:
            payload_items.append(serialize_exam_review_item(question, answer))

    return payload_items, {"totalReviewItems": len(payload_items)}


def session_needs_subjective_grading(db: Session, session: ExamSession) -> bool:
    bundle = load_session_bundle(db, session)
    for item in bundle.items:
        question = bundle.question_map.get(item.question_uid)
        if not question or not answer_type_uses_text_submission(question.answer_type):
            continue
        answer = bundle.answer_map.get(item.question_uid)
        status = str(answer.subjective_grading_status if answer else "not_applicable").strip() or "not_applicable"
        if status in {"not_applicable", "pending", "processing"}:
            return True
    return False


def build_exam_result_payload(db: Session, session: ExamSession) -> dict:
    bundle = load_session_bundle(db, session)
    section_summary: dict[str, dict] = defaultdict(
        lambda: {"section": "", "label": "", "correct": 0, "submitted": 0, "total": 0}
    )
    objective_items: list[dict] = []
    wrong_items: list[dict] = []
    subjective_items: list[dict] = []
    subjective_pending_count = 0
    subjective_processing_count = 0
    subjective_failed_count = 0
    subjective_graded_count = 0
    subjective_awarded_score = 0
    subjective_total_score = 0
    objective_count = 0
    correct_count = 0

    for item in bundle.items:
        question = bundle.question_map.get(item.question_uid)
        if not question:
            continue

        answer = bundle.answer_map.get(item.question_uid)
        bucket = section_summary[question.section]
        bucket["section"] = question.section
        bucket["label"] = get_section_label(question.exam_code, question.section)
        bucket["total"] += 1

        if answer_type_uses_immediate_scoring(question.answer_type):
            # 结果页里即时判分题既要生成逐题列表，也要同步累加分科统计和错题列表。
            objective_count += 1
            submitted_option = str(answer.selected_option if answer else "").strip()
            submitted_answer = str(answer.subjective_answer if answer else "").strip()
            correct_answer = build_reference_answer(question)
            if answer and (submitted_option or submitted_answer):
                bucket["submitted"] += 1

            status = (
                "correct"
                if answer and answer.is_correct
                else "wrong"
                if answer and (submitted_option or submitted_answer)
                else "unanswered"
            )
            objective_items.append(
                {
                    "questionUid": item.question_uid,
                    "examCode": question.exam_code,
                    "year": item.year,
                    "questionId": item.question_id,
                    "section": question.section,
                    "sectionLabel": get_section_label(question.exam_code, question.section),
                    "answerType": question.answer_type,
                    "questionType": question.question_type,
                    "questionTypeCode": question.question_type,
                    "scorerKey": question.scorer_key,
                    "rubricTemplateKey": question.rubric_template_key,
                    "rubricVersion": question.rubric_template_version,
                    "resultViewKey": question.result_view_key,
                    "score": item.score,
                    "title": question.title,
                    "selectedOption": submitted_option,
                    "subjectiveAnswer": submitted_answer,
                    "correctAnswer": correct_answer,
                    "status": status,
                    "isCorrect": bool(answer and answer.is_correct),
                    "scoreAwarded": int(answer.score_awarded or 0) if answer else 0,
                    "gradingResult": answer.subjective_grading_result if answer else {},
                }
            )

            if answer and answer.is_correct:
                bucket["correct"] += 1
                correct_count += 1
            else:
                wrong_items.append(
                    {
                        "questionUid": item.question_uid,
                        "examCode": question.exam_code,
                        "year": item.year,
                        "questionId": item.question_id,
                        "section": question.section,
                        "sectionLabel": get_section_label(question.exam_code, question.section),
                        "answerType": question.answer_type,
                        "questionType": question.question_type,
                        "questionTypeCode": question.question_type,
                        "scorerKey": question.scorer_key,
                        "rubricTemplateKey": question.rubric_template_key,
                        "rubricVersion": question.rubric_template_version,
                        "resultViewKey": question.result_view_key,
                        "score": item.score,
                        "title": question.title,
                        "selectedOption": submitted_option,
                        "subjectiveAnswer": submitted_answer,
                        "correctAnswer": correct_answer,
                        "isCorrect": bool(answer and answer.is_correct),
                        "scoreAwarded": int(answer.score_awarded or 0) if answer else 0,
                        "gradingResult": answer.subjective_grading_result if answer else {},
                    }
                )
            continue

        if answer and (
            (str(answer.subjective_answer_mode or "text") == "image" and normalize_subjective_answer_attachment(answer.subjective_answer_attachment))
            or str(answer.subjective_answer or "").strip()
        ):
            bucket["submitted"] += 1
        grading_status = str(answer.subjective_grading_status if answer else "not_applicable").strip() or "not_applicable"
        subjective_total_score += int(item.score or 0)
        subjective_awarded_score += int(answer.score_awarded or 0) if answer else 0
        if grading_status == "pending":
            subjective_pending_count += 1
        elif grading_status == "processing":
            subjective_processing_count += 1
        elif grading_status == "failed":
            subjective_failed_count += 1
        elif grading_status == "graded":
            subjective_graded_count += 1
        subjective_items.append(
            {
                "questionUid": item.question_uid,
                "examCode": question.exam_code,
                "year": item.year,
                "questionId": item.question_id,
                "section": question.section,
                "sectionLabel": get_section_label(question.exam_code, question.section),
                "title": question.title,
                "answerType": question.answer_type,
                "questionType": question.question_type,
                "questionTypeCode": question.question_type,
                "scorerKey": question.scorer_key,
                "rubricTemplateKey": question.rubric_template_key,
                "rubricVersion": question.rubric_template_version,
                "resultViewKey": question.result_view_key,
                "subjectiveAnswer": answer.subjective_answer if answer else "",
                "subjectiveAnswerMode": answer.subjective_answer_mode if answer else "text",
                "subjectiveAnswerAttachment": normalize_subjective_answer_attachment(
                    answer.subjective_answer_attachment if answer else {}
                ),
                "subjectiveOcrText": answer.subjective_ocr_text if answer else "",
                "subjectiveOcrStatus": answer.subjective_ocr_status if answer else "not_applicable",
                "subjectiveOcrWarnings": normalize_subjective_ocr_warnings(answer.subjective_ocr_warnings if answer else []),
                "subjectiveOcrError": answer.subjective_ocr_error if answer else "",
                "subjectiveOcrProcessedAt": answer.subjective_ocr_processed_at if answer else None,
                "score": item.score,
                "scoreAwarded": answer.score_awarded if answer else 0,
                "gradingStatus": grading_status,
                "gradingSummary": answer.subjective_grading_summary if answer else "",
                "gradingError": answer.subjective_grading_error if answer else "",
                "gradedAt": answer.subjective_graded_at if answer else None,
                "gradingResult": answer.subjective_grading_result if answer else {},
            }
        )

    summary = {
        "objectiveAccuracy": round((correct_count / objective_count) * 100, 1) if objective_count else 0,
        "subjectivePendingCount": subjective_pending_count + subjective_processing_count,
        "subjectiveQueuedCount": subjective_pending_count,
        "subjectiveProcessingCount": subjective_processing_count,
        "subjectiveFailedCount": subjective_failed_count,
        "subjectiveGradedCount": subjective_graded_count,
        "reviewableCount": len(wrong_items) + len(subjective_items),
    }
    final_score_ready = not subjective_pending_count and not subjective_processing_count and not subjective_failed_count
    final_total_score = session.objective_score + subjective_awarded_score if final_score_ready else None
    final_total_possible = session.objective_total_score + subjective_total_score

    return {
        "session": serialize_exam_session(
            session,
            subjective_answered_count=sum(
                1
                for item in subjective_items
                if str(item.get("subjectiveAnswer") or "").strip()
                or str(((item.get("subjectiveAnswerAttachment") or {}).get("url") or "")).strip()
            ),
            subjective_total_count=len(subjective_items),
            subjective_awarded_score=subjective_awarded_score,
            subjective_total_score=subjective_total_score,
            subjective_graded_count=subjective_graded_count,
            subjective_failed_count=subjective_failed_count,
            subjective_pending_count=subjective_pending_count,
            subjective_processing_count=subjective_processing_count,
            final_total_score=final_total_score,
            final_total_possible=final_total_possible,
            final_score_ready=final_score_ready,
        ),
        "summary": summary,
        "sections": list(section_summary.values()),
        "objectiveItems": objective_items,
        "wrongItems": wrong_items,
        "subjectiveItems": subjective_items,
    }


def get_exam_result_payload_for_user(db: Session, *, user: User, exam_code: str, session_id: int) -> dict:
    session = resolve_session_or_404(db, session_id, user, exam_code)
    if session.status == "in_progress":
        raise ConflictError("考试尚未交卷")
    if session.status == "abandoned":
        raise ConflictError("考试已放弃，不能查看结果")
    if session_needs_subjective_grading(db, session):
        queue_subjective_grading_for_session(session.id)
    return build_exam_result_payload(db, session)


def get_exam_review_payload_for_user(db: Session, *, user: User, exam_code: str, session_id: int, scope: str) -> dict:
    session = resolve_session_or_404(db, session_id, user, exam_code)
    if session.status == "in_progress":
        raise ConflictError("考试尚未交卷，暂不能复盘")
    if session.status == "abandoned":
        raise ConflictError("考试已放弃，暂不能复盘")
    if session_needs_subjective_grading(db, session):
        queue_subjective_grading_for_session(session.id)

    items, summary = get_reviewable_exam_items(db, session, scope=scope)
    if session.reviewed_at is None:
        for attempt in range(SQLITE_LOCK_RETRY_ATTEMPTS):
            current_session = db.get(ExamSession, session.id)
            if not current_session:
                break
            if current_session.reviewed_at is not None:
                session = current_session
                break

            current_session.reviewed_at = now_utc()
            db.add(current_session)
            try:
                db.commit()
                db.refresh(current_session)
                session = current_session
                publish_exam_session_event(db, session.id, event="session_reviewed")
                break
            except OperationalError as error:
                db.rollback()
                if not is_sqlite_lock_error(error) or attempt == SQLITE_LOCK_RETRY_ATTEMPTS - 1:
                    raise
                time.sleep(SQLITE_LOCK_RETRY_BASE_DELAY_SECONDS * (attempt + 1))
    return {
        "session": serialize_exam_session(session),
        "summary": summary,
        "items": items,
    }
