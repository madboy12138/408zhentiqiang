"""模考相关序列化工具。

这里把数据库中的会话、题目、作答和复盘项转换成前端直接消费的 payload。
要求是：字段口径稳定、时间统一转 UTC、同一题在不同页面使用相同身份字段。
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.exam_config import get_exam_definition
from app.core.exam_fields import answer_type_uses_formula_submission
from app.core.exam_session_state import resolve_exam_session_states
from app.models import ExamSession, ExamSessionAnswer, ExamSessionItem, Question
from app.services.exam_duration import calculate_used_minutes

def get_section_label(exam_code: str, section_code: str) -> str:
    definition = get_exam_definition(exam_code)
    if not definition:
        return section_code
    for section in definition.sections:
        if section.code == section_code:
            return section.label
    return section_code


def now_utc() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def normalize_subjective_answer_attachment(value: object) -> dict:
    attachment = value if isinstance(value, dict) else {}
    url = str(attachment.get("url") or "").strip()
    if not url:
        return {}
    try:
        size = max(0, int(attachment.get("size") or 0))
    except (TypeError, ValueError):
        size = 0
    return {
        "url": url,
        "filename": str(attachment.get("filename") or "").strip(),
        "contentType": str(attachment.get("contentType") or "").strip(),
        "size": size,
        "uploadedAt": str(attachment.get("uploadedAt") or "").strip(),
    }


def normalize_subjective_ocr_warnings(value: object) -> list[str]:
    return [str(item).strip() for item in (value if isinstance(value, list) else []) if str(item or "").strip()]


def serialize_exam_session(
    session: ExamSession,
    *,
    used_minutes: int | None = None,
    answered_count: int | None = None,
    total_count: int | None = None,
    subjective_answered_count: int | None = None,
    subjective_total_count: int | None = None,
    subjective_awarded_score: int | None = None,
    subjective_total_score: int | None = None,
    subjective_graded_count: int | None = None,
    subjective_failed_count: int | None = None,
    subjective_pending_count: int | None = None,
    subjective_processing_count: int | None = None,
    final_total_score: int | None = None,
    final_total_possible: int | None = None,
    final_score_ready: bool | None = None,
) -> dict:
    # 若调用方没有显式传入 used_minutes，这里会按当前会话状态推导一个默认值，
    # 让列表页和详情页都能拿到可展示的耗时。
    resolved_used_minutes = used_minutes
    if resolved_used_minutes is None:
        finished_at = session.submitted_at if session.status != "in_progress" else now_utc()
        resolved_used_minutes = calculate_used_minutes(
            session.started_at,
            finished_at,
            session.duration_minutes if session.status == "expired" else 0,
        )

    resolved_subjective_failed_count = int(subjective_failed_count or 0)
    resolved_subjective_pending_count = int(subjective_pending_count or 0)
    resolved_subjective_processing_count = int(subjective_processing_count or 0)
    session_states = resolve_exam_session_states(
        status=session.status,
        final_score_ready=bool(final_score_ready),
        subjective_failed_count=resolved_subjective_failed_count,
        subjective_pending_count=resolved_subjective_pending_count,
        subjective_processing_count=resolved_subjective_processing_count,
        has_reviewed=session.reviewed_at is not None,
    )

    return {
        "id": session.id,
        "examCode": session.exam_code,
        "examName": get_exam_definition(session.exam_code).name if get_exam_definition(session.exam_code) else session.exam_code,
        "mode": session.mode,
        "year": session.year,
        "status": session.status,
        "durationMinutes": session.duration_minutes,
        "standardDurationMinutes": session.standard_duration_minutes,
        "roundNo": session.round_no,
        "durationSource": session.duration_source,
        "durationVersion": session.duration_version,
        "durationSnapshot": session.duration_snapshot if isinstance(session.duration_snapshot, dict) else {},
        "startedAt": as_utc(session.started_at),
        "expiresAt": as_utc(session.expires_at),
        "submittedAt": as_utc(session.submitted_at),
        "reviewedAt": as_utc(session.reviewed_at),
        "hasReviewed": session.reviewed_at is not None,
        "resultState": session_states["resultState"],
        "reviewState": session_states["reviewState"],
        "objectiveScore": session.objective_score,
        "objectiveTotalScore": session.objective_total_score,
        "usedMinutes": int(resolved_used_minutes or 0),
        "answeredCount": int(answered_count or 0),
        "totalCount": int(total_count or 0),
        "subjectiveAnsweredCount": int(subjective_answered_count or 0),
        "subjectiveTotalCount": int(subjective_total_count or 0),
        "subjectiveAwardedScore": int(subjective_awarded_score or 0),
        "subjectiveTotalScore": int(subjective_total_score or 0),
        "subjectiveGradedCount": int(subjective_graded_count or 0),
        "subjectiveFailedCount": resolved_subjective_failed_count,
        "subjectivePendingCount": resolved_subjective_pending_count,
        "subjectiveProcessingCount": resolved_subjective_processing_count,
        "finalTotalScore": final_total_score,
        "finalTotalPossible": final_total_possible,
        "finalScoreReady": bool(final_score_ready),
    }


def serialize_question(question: Question) -> dict:
    # 模考里的题目结构和题库主查询尽量保持一致，减少前端按来源写分支。
    return {
        "id": question.id,
        "questionUid": question.question_uid,
        "examCode": question.exam_code,
        "year": question.year,
        "questionId": question.question_id,
        "answerType": question.answer_type,
        "questionType": question.question_type,
        "questionTypeCode": question.question_type,
        "scorerKey": question.scorer_key,
        "rubricTemplateKey": question.rubric_template_key,
        "rubricVersion": question.rubric_template_version,
        "resultViewKey": question.result_view_key,
        "section": question.section,
        "score": question.score,
        "title": question.title,
        "stem": question.stem,
        "analysis": question.analysis,
        "pointIds": question.point_ids,
        "options": question.options,
        "answer": question.answer,
        "subQuestions": question.sub_questions,
        "gradingRubric": question.grading_rubric or {},
    }


def serialize_exam_item(item: ExamSessionItem, question: Question | None) -> dict:
    payload = {
        "questionUid": item.question_uid,
        "examCode": question.exam_code if question else "",
        "year": item.year,
        "questionId": item.question_id,
        "orderNo": item.order_no,
        "section": item.section,
        "sectionLabel": get_section_label(question.exam_code if question else "", item.section),
        "answerType": item.answer_type,
        "questionType": item.question_type,
        "score": item.score,
    }
    if question:
        # 会话题项补充题目详情后，仍以会话快照中的顺序和分值为准，
        # 避免题库后续变更影响这场考试的展示语义。
        payload.update(serialize_question(question))
        payload["orderNo"] = item.order_no
        payload["score"] = item.score
    return payload


def serialize_exam_answer(answer: ExamSessionAnswer) -> dict:
    return {
        "questionUid": answer.question_uid,
        "selectedOption": answer.selected_option,
        "subjectiveAnswer": answer.subjective_answer,
        "subjectiveAnswerMode": answer.subjective_answer_mode,
        "subjectiveAnswerAttachment": normalize_subjective_answer_attachment(answer.subjective_answer_attachment),
        "subjectiveOcrText": answer.subjective_ocr_text,
        "subjectiveOcrStatus": answer.subjective_ocr_status,
        "subjectiveOcrWarnings": normalize_subjective_ocr_warnings(answer.subjective_ocr_warnings),
        "subjectiveOcrError": answer.subjective_ocr_error,
        "subjectiveOcrProcessedAt": as_utc(answer.subjective_ocr_processed_at),
        "isMarked": answer.is_marked,
        "savedAt": as_utc(answer.saved_at),
        "isCorrect": answer.is_correct,
        "scoreAwarded": answer.score_awarded,
        "subjectiveGradingStatus": answer.subjective_grading_status,
        "subjectiveGradingSummary": answer.subjective_grading_summary,
        "subjectiveGradingResult": answer.subjective_grading_result or {},
        "subjectiveGradedAt": as_utc(answer.subjective_graded_at),
        "subjectiveGradingError": answer.subjective_grading_error,
    }


def build_reference_answer(question: Question) -> str:
    # 主观题优先使用 question.answer；若答案拆在 subQuestions 里，
    # 再按子问顺序拼成一段供复盘页展示的参考答案。
    if answer_type_uses_formula_submission(question.answer_type):
        rubric = question.grading_rubric if isinstance(question.grading_rubric, dict) else {}
        extension = rubric.get("extension") if isinstance(rubric.get("extension"), dict) else {}
        return str(extension.get("correctAnswer") or "").strip()

    reference_answer = str(question.answer or "").strip()
    if reference_answer or not isinstance(question.sub_questions, list):
        return reference_answer

    reference_bits: list[str] = []
    for index, sub_question in enumerate(question.sub_questions, start=1):
        if not isinstance(sub_question, dict):
            continue
        sub_answer = str(sub_question.get("answer") or "").strip()
        if not sub_answer:
            continue
        label = sub_question.get("id") or index
        reference_bits.append(f"{label}. {sub_answer}")
    return "\n".join(reference_bits).strip()


def serialize_exam_review_item(question: Question, answer: ExamSessionAnswer | None) -> dict:
    # 复盘项会同时携带原题信息、用户作答和参考答案，避免前端再拼装多份数据源。
    return {
        "questionUid": question.question_uid,
        "examCode": question.exam_code,
        "year": question.year,
        "questionId": question.question_id,
        "section": question.section,
        "sectionLabel": get_section_label(question.exam_code, question.section),
        "pointIds": question.point_ids,
        "title": question.title,
        "answerType": question.answer_type,
        "questionType": question.question_type,
        "questionTypeCode": question.question_type,
        "scorerKey": question.scorer_key,
        "rubricTemplateKey": question.rubric_template_key,
        "rubricVersion": question.rubric_template_version,
        "resultViewKey": question.result_view_key,
        "score": question.score,
        "stem": question.stem,
        "analysis": question.analysis,
        "options": question.options,
        "correctAnswer": build_reference_answer(question),
        "selectedOption": answer.selected_option if answer else "",
        "subjectiveAnswer": answer.subjective_answer if answer else "",
        "subjectiveAnswerMode": answer.subjective_answer_mode if answer else "text",
        "subjectiveAnswerAttachment": normalize_subjective_answer_attachment(
            answer.subjective_answer_attachment if answer else {}
        ),
        "subjectiveOcrText": answer.subjective_ocr_text if answer else "",
        "subjectiveOcrStatus": answer.subjective_ocr_status if answer else "not_applicable",
        "subjectiveOcrWarnings": normalize_subjective_ocr_warnings(answer.subjective_ocr_warnings if answer else []),
        "subjectiveOcrError": answer.subjective_ocr_error if answer else "",
        "subjectiveOcrProcessedAt": as_utc(answer.subjective_ocr_processed_at) if answer else None,
        "scoreAwarded": answer.score_awarded if answer else 0,
        "gradingStatus": answer.subjective_grading_status if answer else "not_applicable",
        "gradingSummary": answer.subjective_grading_summary if answer else "",
        "gradingResult": answer.subjective_grading_result if answer else {},
        "gradedAt": as_utc(answer.subjective_graded_at) if answer else None,
        "gradingError": answer.subjective_grading_error if answer else "",
        "referenceAnswer": build_reference_answer(question),
        "subQuestions": question.sub_questions,
        "gradingRubric": question.grading_rubric or {},
    }
