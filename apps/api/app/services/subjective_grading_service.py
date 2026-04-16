from __future__ import annotations

import json
import re
import threading
from collections.abc import Iterable
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import ObjectDeletedError, StaleDataError

from app.adapters.exam_subjective_attachment_storage import resolve_managed_exam_subjective_attachment_path
from app.core.config import settings
from app.core.exam_fields import answer_type_uses_text_submission
from app.db.session import SessionLocal
from app.models import ExamSession, ExamSessionAnswer, ExamSessionItem, Question
from app.services.exam_serializers import now_utc
from app.services.exam_stats import refresh_session_metric_snapshots
from app.services.exam_streams import publish_exam_session_event
from app.services.authoring.rubric_schema import parse_grading_rubric
from app.services.scoring_contracts import build_scoring_result_contract
from app.services.scoring_metadata_service import (
    derive_question_type_semantics_from_config,
    resolve_question_type_semantics,
)
from app.services.subjective_ocr_service import call_subjective_ocr_model

SUBJECTIVE_GRADING_STATUSES = {"not_applicable", "pending", "processing", "graded", "failed"}
_running_session_ids: set[int] = set()
_running_session_lock = threading.Lock()


def extract_json_object(text: str) -> dict[str, Any]:
    payload = str(text or "").strip()
    if not payload:
        raise ValueError("模型没有返回内容。")
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", payload, flags=re.S)
        if not match:
            raise ValueError("模型返回内容不是合法 JSON。") from None
        return json.loads(match.group(0))


def fnum(raw_value: Any, fallback: float = 0.0) -> float:
    try:
        return float(raw_value)
    except (TypeError, ValueError):
        return float(fallback)


def clip_text(raw_value: Any, *, max_length: int = 800) -> str:
    text = str(raw_value or "").strip()
    return text[:max_length]


def build_exam_grading_context(*, question: Question) -> dict[str, str]:
    try:
        with SessionLocal() as db:
            semantics = resolve_question_type_semantics(
                db,
                exam_code=question.exam_code,
                section_code=question.section,
                answer_type=question.answer_type,
                question_type_code=question.question_type,
            )
    except Exception:
        semantics = derive_question_type_semantics_from_config(
            exam_code=question.exam_code,
            section_code=question.section,
            answer_type=question.answer_type,
            question_type_code=question.question_type,
        )
    return {
        "examCode": semantics["examCode"],
        "examName": semantics["examName"],
        "sectionCode": semantics["sectionCode"],
        "sectionLabel": semantics["sectionLabel"],
        "questionTypeCode": semantics["questionTypeCode"],
        "questionTypeLabel": semantics["questionTypeLabel"],
        "examContextLabel": f"{semantics['examName']} / {semantics['sectionLabel']} / {semantics['questionTypeLabel']}",
        "scorerKey": semantics["scorerKey"],
        "rubricTemplateKey": semantics["rubricTemplateKey"],
        "rubricVersion": semantics["rubricVersion"],
        "resultViewKey": semantics["resultViewKey"],
    }


def grading_system_prompt(exam_context: dict[str, str]) -> str:
    return (
        "你是一名严谨的考研主观题阅卷专家。"
        f"当前考试语境：{exam_context['examContextLabel']}（examCode={exam_context['examCode']}）。"
        "你的任务是依据正式评分依据 gradingRubric 对考生作答进行判分。"
        "你必须严格遵守评分依据中的 result / reasoning / scoringPoints / requires / blocking / partialPolicy。"
        "不能自行修改标准答案，不能凭自己的解题结果改判。"
        "如果评分依据中存在依赖关系，必须先检查前置项是否命中。"
        "证据必须来自学生原文，不得编造。"
        "输出必须且只能是一个合法 JSON 对象，不要输出 Markdown。"
    )


def grading_user_prompt(
    *,
    question: Question,
    exam_context: dict[str, str],
    grading_rubric: dict[str, Any],
    answer_text: str,
) -> str:
    schema = {
        "totalScore": 0,
        "overallFeedback": "总评",
        "strengths": ["优点"],
        "missingPoints": ["缺失点"],
        "subQuestionResults": [
            {
                "label": "(1)",
                "prompt": "评分小项说明",
                "questionType": "reasoning",
                "awardedScore": 0,
                "summary": "这一评分小项的判分总结",
                "sourceQuestionLabels": ["(1)"],
                "sourceQuestionIndexes": [1],
                "requires": [],
                "blocking": False,
                "partialPolicy": "allow_partial",
                "evidenceQuote": "学生原文片段",
                "missingPoints": ["缺失点"],
                "resultEvaluation": {
                    "matched": False,
                    "matchedAnswer": "",
                    "reason": "结果型小项的说明"
                },
                "scoringPointResults": [
                    {
                        "title": "采分点",
                        "awardedScore": 0,
                        "reason": "给分理由",
                        "evidenceQuote": "学生原文片段",
                        "requires": [],
                        "blocking": False,
                        "partialPolicy": "allow_partial"
                    }
                ]
            }
        ]
    }
    reference_answer = str(question.answer or "").strip()
    return (
        "请根据正式评分依据为这道主观题判分。\n"
        f"考试语境：{json.dumps(exam_context, ensure_ascii=False)}\n"
        f"题目标题：{json.dumps(question.title, ensure_ascii=False)}\n"
        f"题干：{json.dumps(question.stem, ensure_ascii=False)}\n"
        f"题目展示小问：{json.dumps(question.sub_questions or [], ensure_ascii=False)}\n"
        f"参考答案：{json.dumps(reference_answer, ensure_ascii=False)}\n"
        f"解析：{json.dumps(question.analysis or '', ensure_ascii=False)}\n"
        f"正式评分依据：{json.dumps(grading_rubric, ensure_ascii=False)}\n"
        f"学生作答：{json.dumps(answer_text, ensure_ascii=False)}\n"
        "要求："
        "1. 只依据正式评分依据 gradingRubric 判分。"
        "2. sourceQuestionLabels/sourceQuestionIndexes 仅用于说明评分小项来源，不要求与展示小问一一等长。"
        "3. result 小项若未命中标准结果，不要因理由看起来合理而额外给分，除非正式评分依据中另有可得分的 reasoning 小项。"
        "4. reasoning 小项必须按 scoringPointResults 逐点给分。"
        "5. 若某评分小项或采分点存在 requires 且 blocking=true，而前置项未命中，则当前项不得分。"
        "6. totalScore 不得超过正式评分依据 totalScore，单个评分小项 awardedScore 不得超过该项 maxScore。"
        "7. evidenceQuote 必须直接引用学生原文；没有证据时返回空字符串。"
        "8. 只返回合法 JSON。\n"
        f"JSON 结构参考：{json.dumps(schema, ensure_ascii=False)}"
    )


def call_subjective_grading_model(*, question: Question, grading_rubric: dict[str, Any], answer_text: str) -> dict[str, Any]:
    if not settings.subjective_grading_api_key:
        raise RuntimeError("后端尚未配置 SUBJECTIVE_GRADING_API_KEY。")
    exam_context = build_exam_grading_context(question=question)

    payload = {
        "model": settings.subjective_grading_model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": grading_system_prompt(exam_context)},
            {
                "role": "user",
                "content": grading_user_prompt(
                    question=question,
                    exam_context=exam_context,
                    grading_rubric=grading_rubric,
                    answer_text=answer_text,
                ),
            },
        ],
    }
    headers = {
        "Authorization": f"Bearer {settings.subjective_grading_api_key}",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=settings.subjective_grading_timeout_seconds) as client:
        response = client.post(
            f"{settings.subjective_grading_base_url.rstrip('/')}/chat/completions",
            headers=headers,
            json=payload,
        )

    response_payload = response.json() if response.content else {}
    if response.status_code >= 400:
        detail = response_payload.get("error", {}).get("message") or response_payload.get("detail") or "主观题判分失败"
        raise RuntimeError(str(detail))

    raw_text = ""
    choices = response_payload.get("choices") if isinstance(response_payload, dict) else None
    if isinstance(choices, list) and choices:
        raw_text = str(((choices[0] or {}).get("message") or {}).get("content") or "")
    parsed = extract_json_object(raw_text)
    return {
        "parsedJson": parsed,
        "rawResponseText": raw_text,
        "model": settings.subjective_grading_model,
        "baseUrl": settings.subjective_grading_base_url,
        "requestId": response.headers.get("x-request-id", ""),
    }


def _index_rubric_items_by_label(grading_rubric: dict[str, Any]) -> dict[str, dict[str, Any]]:
    items = grading_rubric.get("subQuestions") if isinstance(grading_rubric.get("subQuestions"), list) else []
    return {
        str(item.get("label") or "").strip(): item
        for item in items
        if isinstance(item, dict) and str(item.get("label") or "").strip()
    }


def coerce_grading_output(parsed: dict[str, Any], grading_rubric: dict[str, Any]) -> dict[str, Any]:
    rubric_items = grading_rubric.get("subQuestions") if isinstance(grading_rubric, dict) else []
    rubric_total = fnum(grading_rubric.get("totalScore"), 0.0)
    rubric_by_label = _index_rubric_items_by_label(grading_rubric)
    raw_results = parsed.get("subQuestionResults") if isinstance(parsed.get("subQuestionResults"), list) else []

    normalized_results: list[dict[str, Any]] = []
    for item in raw_results:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or "").strip()
        rubric_item = rubric_by_label.get(label)
        if not rubric_item:
            continue
        max_score = fnum(rubric_item.get("maxScore"), 0.0)
        question_type = str(rubric_item.get("questionType") or "reasoning").strip()
        awarded_score = max(0.0, min(fnum(item.get("awardedScore"), 0.0), max_score))

        scoring_point_results: list[dict[str, Any]] = []
        raw_point_results = item.get("scoringPointResults") if isinstance(item.get("scoringPointResults"), list) else []
        rubric_points = rubric_item.get("scoringPoints") if isinstance(rubric_item.get("scoringPoints"), list) else []
        rubric_point_by_title = {
            str(point.get("title") or "").strip(): point for point in rubric_points if isinstance(point, dict)
        }
        for point_result in raw_point_results:
            if not isinstance(point_result, dict):
                continue
            point_title = str(point_result.get("title") or "").strip()
            rubric_point = rubric_point_by_title.get(point_title)
            point_max = fnum(rubric_point.get("maxScore"), 0.0) if rubric_point else 0.0
            scoring_point_results.append(
                {
                    "title": point_title,
                    "awardedScore": max(0.0, min(fnum(point_result.get("awardedScore"), 0.0), point_max)),
                    "reason": clip_text(point_result.get("reason"), max_length=500),
                    "evidenceQuote": clip_text(point_result.get("evidenceQuote"), max_length=240),
                    "requires": list(point_result.get("requires") or []),
                    "blocking": bool(point_result.get("blocking")),
                    "partialPolicy": str(point_result.get("partialPolicy") or "allow_partial"),
                }
            )

        result_evaluation = item.get("resultEvaluation") if isinstance(item.get("resultEvaluation"), dict) else {}
        normalized_results.append(
            {
                "label": label,
                "prompt": str(item.get("prompt") or rubric_item.get("prompt") or "").strip(),
                "questionType": question_type,
                "awardedScore": awarded_score,
                "summary": clip_text(item.get("summary"), max_length=500),
                "sourceQuestionLabels": list(rubric_item.get("sourceQuestionLabels") or []),
                "sourceQuestionIndexes": list(rubric_item.get("sourceQuestionIndexes") or []),
                "requires": list(rubric_item.get("requires") or []),
                "blocking": bool(rubric_item.get("blocking")),
                "partialPolicy": str(rubric_item.get("partialPolicy") or "allow_partial"),
                "evidenceQuote": clip_text(item.get("evidenceQuote"), max_length=240),
                "missingPoints": [clip_text(point, max_length=160) for point in (item.get("missingPoints") or []) if str(point or "").strip()],
                "resultEvaluation": {
                    "matched": bool(result_evaluation.get("matched")),
                    "matchedAnswer": clip_text(result_evaluation.get("matchedAnswer"), max_length=160),
                    "reason": clip_text(result_evaluation.get("reason"), max_length=400),
                },
                "scoringPointResults": scoring_point_results,
            }
        )

    if not normalized_results and rubric_items:
        for rubric_item in rubric_items:
            if not isinstance(rubric_item, dict):
                continue
            normalized_results.append(
                {
                    "label": str(rubric_item.get("label") or "").strip(),
                    "prompt": str(rubric_item.get("prompt") or "").strip(),
                    "questionType": str(rubric_item.get("questionType") or "reasoning").strip(),
                    "awardedScore": 0.0,
                    "summary": "",
                    "sourceQuestionLabels": list(rubric_item.get("sourceQuestionLabels") or []),
                    "sourceQuestionIndexes": list(rubric_item.get("sourceQuestionIndexes") or []),
                    "requires": list(rubric_item.get("requires") or []),
                    "blocking": bool(rubric_item.get("blocking")),
                    "partialPolicy": str(rubric_item.get("partialPolicy") or "allow_partial"),
                    "evidenceQuote": "",
                    "missingPoints": [],
                    "resultEvaluation": {"matched": False, "matchedAnswer": "", "reason": ""},
                    "scoringPointResults": [],
                }
            )

    computed_total = round(sum(fnum(item.get("awardedScore"), 0.0) for item in normalized_results), 2)
    total_score = max(0.0, min(fnum(parsed.get("totalScore"), computed_total), rubric_total or computed_total))
    if not rubric_total:
        total_score = computed_total
    else:
        total_score = min(total_score, computed_total if computed_total > 0 else rubric_total)

    return {
        "totalScore": round(total_score, 2),
        "overallFeedback": clip_text(parsed.get("overallFeedback"), max_length=800),
        "strengths": [clip_text(item, max_length=160) for item in (parsed.get("strengths") or []) if str(item or "").strip()],
        "missingPoints": [clip_text(item, max_length=160) for item in (parsed.get("missingPoints") or []) if str(item or "").strip()],
        "subQuestionResults": normalized_results,
    }


def build_empty_subjective_grading_result(*, question: Question, reason: str) -> dict[str, Any]:
    grading_rubric = parse_grading_rubric(
        question.grading_rubric or {},
        default_status="published",
        template_key=str(question.rubric_template_key or "").strip(),
        template_version=str(question.rubric_template_version or "").strip(),
        question_type=str(question.question_type or "").strip(),
    )
    rubric_items = grading_rubric.get("subQuestions") if isinstance(grading_rubric.get("subQuestions"), list) else []
    return {
        "totalScore": 0.0,
        "overallFeedback": reason,
        "strengths": [],
        "missingPoints": [],
        "subQuestionResults": [
            {
                "label": str(item.get("label") or "").strip(),
                "prompt": str(item.get("prompt") or "").strip(),
                "questionType": str(item.get("questionType") or "reasoning").strip(),
                "awardedScore": 0.0,
                "summary": "",
                "sourceQuestionLabels": list(item.get("sourceQuestionLabels") or []),
                "sourceQuestionIndexes": list(item.get("sourceQuestionIndexes") or []),
                "requires": list(item.get("requires") or []),
                "blocking": bool(item.get("blocking")),
                "partialPolicy": str(item.get("partialPolicy") or "allow_partial"),
                "evidenceQuote": "",
                "missingPoints": [],
                "resultEvaluation": {"matched": False, "matchedAnswer": "", "reason": ""},
                "scoringPointResults": [],
            }
            for item in rubric_items
            if isinstance(item, dict)
        ],
    }


def build_empty_subjective_grading_contract(
    *,
    question: Question,
    reason: str,
    item_score: int,
) -> dict[str, Any]:
    legacy_result = build_empty_subjective_grading_result(question=question, reason=reason)
    exam_context = build_exam_grading_context(question=question)
    return build_scoring_result_contract(
        legacy_result=legacy_result,
        scorer_key=str(question.scorer_key or exam_context.get("scorerKey") or "subjective_rubric").strip(),
        rubric_template_key=str(question.rubric_template_key or exam_context.get("rubricTemplateKey") or "").strip(),
        rubric_version=str(question.rubric_template_version or exam_context.get("rubricVersion") or "").strip(),
        result_view_key=str(question.result_view_key or exam_context.get("resultViewKey") or "subjective").strip(),
        question_type_code=str(question.question_type or "").strip(),
        max_score=item_score,
    )


def mark_answer_as_subjective_pending(answer: ExamSessionAnswer) -> None:
    answer.subjective_grading_status = "pending"
    answer.subjective_grading_summary = ""
    answer.subjective_grading_result = {}
    answer.subjective_graded_at = None
    answer.subjective_grading_error = ""
    if str(answer.subjective_answer_mode or "text") == "image":
        answer.subjective_ocr_status = "pending"
        answer.subjective_ocr_text = ""
        answer.subjective_ocr_warnings = []
        answer.subjective_ocr_error = ""
        answer.subjective_ocr_processed_at = None
    else:
        answer.subjective_ocr_status = "not_applicable"
        answer.subjective_ocr_text = ""
        answer.subjective_ocr_warnings = []
        answer.subjective_ocr_error = ""
        answer.subjective_ocr_processed_at = None


def _ensure_subjective_answer_row(
    db: Session,
    *,
    session_id: int,
    question_uid: str,
    default_marked: bool = False,
) -> ExamSessionAnswer:
    answer = db.scalar(
        select(ExamSessionAnswer).where(
            ExamSessionAnswer.session_id == session_id,
            ExamSessionAnswer.question_uid == question_uid,
        )
    )
    if answer:
        return answer
    answer = ExamSessionAnswer(
        session_id=session_id,
        question_uid=question_uid,
        is_marked=default_marked,
    )
    db.add(answer)
    db.flush()
    return answer


def _load_subjective_answer_by_id(db: Session, *, answer_id: int) -> ExamSessionAnswer | None:
    return db.scalar(select(ExamSessionAnswer).where(ExamSessionAnswer.id == answer_id))


def _exam_session_exists(db: Session, *, session_id: int) -> bool:
    return db.scalar(select(ExamSession.id).where(ExamSession.id == session_id)) is not None


def _answer_attachment_url(answer: ExamSessionAnswer) -> str:
    attachment = answer.subjective_answer_attachment if isinstance(answer.subjective_answer_attachment, dict) else {}
    return str(attachment.get("url") or "").strip()


def _answer_grading_text(answer: ExamSessionAnswer) -> str:
    if str(answer.subjective_answer_mode or "text") == "image":
        return str(answer.subjective_ocr_text or "").strip()
    return str(answer.subjective_answer or "").strip()


def _mark_image_ocr_failed(answer: ExamSessionAnswer, reason: str) -> None:
    message = clip_text(reason, max_length=800) or "图片识别失败，暂不能自动判分。"
    answer.subjective_ocr_status = "failed"
    answer.subjective_ocr_error = message
    answer.subjective_ocr_processed_at = now_utc()
    answer.subjective_grading_status = "failed"
    answer.subjective_grading_summary = "图片识别失败，暂不能自动判分。"
    answer.subjective_grading_result = {}
    answer.subjective_graded_at = now_utc()
    answer.subjective_grading_error = message
    answer.score_awarded = 0


def _resolve_grading_answer_text(
    db: Session,
    *,
    answer: ExamSessionAnswer,
    question: Question,
) -> str | None:
    if str(answer.subjective_answer_mode or "text") != "image":
        return str(answer.subjective_answer or "").strip()

    if str(answer.subjective_ocr_status or "") == "completed" and str(answer.subjective_ocr_text or "").strip():
        return str(answer.subjective_ocr_text or "").strip()

    original_attachment_url = _answer_attachment_url(answer)
    if not original_attachment_url:
        return ""

    attachment_path = resolve_managed_exam_subjective_attachment_path(answer.subjective_answer_attachment)
    if not attachment_path:
        _mark_image_ocr_failed(answer, "图片作答原图不可用，暂不能自动识别。")
        db.add(answer)
        return None

    attachment = answer.subjective_answer_attachment if isinstance(answer.subjective_answer_attachment, dict) else {}
    mime_type = str(attachment.get("contentType") or "").strip().lower() or "image/png"
    image_bytes = attachment_path.read_bytes()

    answer.subjective_ocr_status = "processing"
    answer.subjective_ocr_error = ""
    answer.subjective_grading_status = "processing"
    answer.subjective_grading_error = ""
    db.add(answer)
    db.commit()
    db.refresh(answer)
    publish_exam_session_event(db, answer.session_id, event="session_updated")

    try:
        ocr_result = call_subjective_ocr_model(
            image_bytes=image_bytes,
            mime_type=mime_type,
            title=str(question.title or "").strip(),
            stem=str(question.stem or "").strip(),
            exam_context=build_exam_grading_context(question=question),
        )
    except Exception as exc:  # noqa: BLE001
        latest_answer = _load_subjective_answer_by_id(db, answer_id=int(answer.id))
        if latest_answer:
            _mark_image_ocr_failed(latest_answer, str(exc))
            db.add(latest_answer)
        return None

    latest_answer = _load_subjective_answer_by_id(db, answer_id=int(answer.id))
    if not latest_answer:
        return None
    if str(latest_answer.subjective_answer_mode or "text") != "image" or _answer_attachment_url(latest_answer) != original_attachment_url:
        mark_answer_as_subjective_pending(latest_answer)
        db.add(latest_answer)
        return None

    recognized_text = str(ocr_result.get("recognizedText") or "").strip()
    if not recognized_text:
        _mark_image_ocr_failed(latest_answer, "OCR 未返回有效文本。")
        db.add(latest_answer)
        return None

    latest_answer.subjective_ocr_text = recognized_text
    latest_answer.subjective_ocr_status = "completed"
    latest_answer.subjective_ocr_warnings = [clip_text(item, max_length=160) for item in (ocr_result.get("warnings") or []) if str(item or "").strip()]
    latest_answer.subjective_ocr_error = ""
    latest_answer.subjective_ocr_processed_at = now_utc()
    db.add(latest_answer)
    return recognized_text


def prepare_subjective_grading_for_session(db: Session, session: ExamSession, items: Iterable[ExamSessionItem], questions: dict[str, Question]) -> None:
    for item in items:
        question = questions.get(item.question_uid)
        if not question or not answer_type_uses_text_submission(question.answer_type):
            continue
        answer = _ensure_subjective_answer_row(db, session_id=session.id, question_uid=item.question_uid)
        mark_answer_as_subjective_pending(answer)
        db.add(answer)
    db.commit()


def _grade_single_subjective_answer(
    db: Session,
    *,
    answer: ExamSessionAnswer,
    question: Question,
    item_score: int,
) -> None:
    answer_id = int(answer.id)
    grading_rubric = parse_grading_rubric(
        question.grading_rubric or {},
        default_status="published",
        template_key=str(question.rubric_template_key or "").strip(),
        template_version=str(question.rubric_template_version or "").strip(),
        question_type=str(question.question_type or "").strip(),
    )
    rubric_items = grading_rubric.get("subQuestions") if isinstance(grading_rubric.get("subQuestions"), list) else []
    if not rubric_items:
        answer.subjective_grading_status = "failed"
        answer.subjective_grading_summary = "该主观题尚未配置正式评分依据，暂不能自动判分。"
        answer.subjective_grading_result = {}
        answer.subjective_graded_at = now_utc()
        answer.subjective_grading_error = "missing_grading_rubric"
        answer.score_awarded = 0
        db.add(answer)
        return

    answer_text = _resolve_grading_answer_text(db, answer=answer, question=question)
    if answer_text is None:
        return
    if not answer_text:
        empty_result = build_empty_subjective_grading_contract(
            question=question,
            reason="未作答，主观题记 0 分。",
            item_score=item_score,
        )
        if str(answer.subjective_answer_mode or "text") == "image" and not _answer_attachment_url(answer):
            answer.subjective_ocr_status = "not_applicable"
            answer.subjective_ocr_error = ""
        answer.subjective_grading_status = "graded"
        answer.subjective_grading_summary = empty_result["summary"] or "未作答，主观题记 0 分。"
        answer.subjective_grading_result = empty_result
        answer.subjective_graded_at = now_utc()
        answer.subjective_grading_error = ""
        answer.score_awarded = 0
        db.add(answer)
        return

    answer.subjective_grading_status = "processing"
    answer.subjective_grading_error = ""
    db.add(answer)
    db.commit()
    db.refresh(answer)
    publish_exam_session_event(db, answer.session_id, event="session_updated")

    try:
        from app.services.scoring_orchestrator import score_question_answer

        scoring_result, _semantics = score_question_answer(
            db,
            question=question,
            grading_rubric=grading_rubric,
            answer_text=answer_text,
            item_score=item_score,
        )
        latest_answer = _load_subjective_answer_by_id(db, answer_id=answer_id)
        if not latest_answer:
            return
        if _answer_grading_text(latest_answer) != answer_text:
            mark_answer_as_subjective_pending(latest_answer)
            db.add(latest_answer)
            return

        latest_answer.subjective_grading_status = "graded"
        latest_answer.subjective_grading_summary = scoring_result.get("summary") or "主观题已完成自动判分。"
        latest_answer.subjective_grading_result = scoring_result
        latest_answer.subjective_graded_at = now_utc()
        latest_answer.subjective_grading_error = ""
        latest_answer.score_awarded = int(
            round(min(fnum(scoring_result.get("awardedScore"), 0.0), float(item_score or 0)))
        )
        db.add(latest_answer)
    except Exception as exc:  # noqa: BLE001
        latest_answer = _load_subjective_answer_by_id(db, answer_id=answer_id)
        if not latest_answer:
            return
        if _answer_grading_text(latest_answer) != answer_text:
            mark_answer_as_subjective_pending(latest_answer)
            db.add(latest_answer)
            return

        latest_answer.subjective_grading_status = "failed"
        latest_answer.subjective_grading_summary = "主观题自动判分失败，请稍后重试。"
        latest_answer.subjective_grading_result = {}
        latest_answer.subjective_graded_at = now_utc()
        latest_answer.subjective_grading_error = clip_text(str(exc), max_length=800)
        latest_answer.score_awarded = 0
        db.add(latest_answer)


def _mark_unexpected_subjective_failure(answer: ExamSessionAnswer, error: Exception) -> None:
    answer.subjective_grading_status = "failed"
    answer.subjective_grading_summary = "主观题自动判分失败，请稍后重试。"
    answer.subjective_grading_result = {}
    answer.subjective_graded_at = now_utc()
    answer.subjective_grading_error = clip_text(str(error), max_length=800)
    answer.score_awarded = 0


def run_subjective_grading_for_session(session_id: int) -> None:
    try:
        with SessionLocal() as db:
            session = db.scalar(select(ExamSession).where(ExamSession.id == session_id))
            if not session or session.status not in {"submitted", "expired"}:
                return
            active_session_id = int(session.id)

            items = db.scalars(
                select(ExamSessionItem)
                .where(ExamSessionItem.session_id == active_session_id)
                .order_by(ExamSessionItem.order_no.asc())
            ).all()
            item_snapshots = [
                (str(item.question_uid or ""), int(item.score or 0))
                for item in items
            ]
            question_map = {
                question.question_uid: question
                for question in db.scalars(
                    select(Question).where(Question.question_uid.in_([question_uid for question_uid, _ in item_snapshots]))
                ).all()
            }

            for question_uid, item_score in item_snapshots:
                question = question_map.get(question_uid)
                if not question or not answer_type_uses_text_submission(question.answer_type):
                    continue
                if not _exam_session_exists(db, session_id=active_session_id):
                    return
                answer_id = 0
                try:
                    answer = _ensure_subjective_answer_row(db, session_id=active_session_id, question_uid=question_uid)
                    if str(answer.subjective_grading_status or "").strip() == "graded":
                        continue
                    answer_id = int(answer.id)
                    _grade_single_subjective_answer(db, answer=answer, question=question, item_score=item_score)
                    db.commit()
                except (IntegrityError, ObjectDeletedError, StaleDataError):
                    db.rollback()
                    if not _exam_session_exists(db, session_id=active_session_id):
                        return
                    if answer_id and not _load_subjective_answer_by_id(db, answer_id=answer_id):
                        continue
                    raise
                except Exception as exc:  # noqa: BLE001
                    db.rollback()
                    if not _exam_session_exists(db, session_id=active_session_id):
                        return
                    latest_answer = _load_subjective_answer_by_id(db, answer_id=answer_id) if answer_id else None
                    if latest_answer:
                        _mark_unexpected_subjective_failure(latest_answer, exc)
                        db.add(latest_answer)
                        db.commit()
                    else:
                        raise

                publish_exam_session_event(db, active_session_id, event="session_updated")

            refreshed_session = db.get(ExamSession, active_session_id)
            if refreshed_session:
                refresh_session_metric_snapshots(db, refreshed_session)
                db.commit()
                publish_exam_session_event(db, active_session_id, event="session_updated")
    finally:
        with _running_session_lock:
            _running_session_ids.discard(session_id)


def queue_subjective_grading_for_session(session_id: int) -> bool:
    with _running_session_lock:
        if session_id in _running_session_ids:
            return False
        _running_session_ids.add(session_id)

    worker = threading.Thread(target=run_subjective_grading_for_session, args=(session_id,), daemon=True)
    worker.start()
    return True
