from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exam_config import require_exam_definition
from app.core.exam_fields import answer_type_uses_formula_submission, answer_type_uses_option_selection
from app.models import ExamSession, ExamSessionAnswer, ExamSessionItem, Question, User
from app.services.blank_scoring import build_blank_scoring_result
from app.services.exam_duration import (
    DURATION_SOURCE_DYNAMIC_V2,
    DURATION_VERSION_V2,
    FINISHED_SESSION_STATUSES,
    build_duration_recommendation,
)
from app.services.exam_stats import build_session_metric_map, refresh_session_metric_snapshots
from app.services.exam_serializers import as_utc, now_utc, serialize_exam_item, serialize_exam_session
from app.services.exam_streams import publish_exam_session_event
from app.services.agent_mock_exam_bridge import record_mock_exam_submission_from_api
from app.services.service_errors import ConflictError, NotFoundError, ValidationError
from app.services.subjective_grading_service import prepare_subjective_grading_for_session
from .shared import load_session_bundle, score_question_item

ALLOWED_EXAM_MODES = {"year_full"}


def finalize_session(db: Session, session: ExamSession, status: str = "submitted") -> ExamSession:
    bundle = load_session_bundle(db, session)
    objective_score = 0
    objective_total_score = 0

    for item in bundle.items:
        question = bundle.question_map.get(item.question_uid)
        if not question:
            continue

        answer = bundle.answer_map.get(item.question_uid)
        if answer_type_uses_option_selection(question.answer_type):
            objective_total_score += item.score
            if not answer:
                continue

            is_correct = str(answer.selected_option or "").strip().upper() == str(question.answer or "").strip().upper()
            answer.is_correct = is_correct
            answer.score_awarded = item.score if is_correct else 0
            answer.subjective_grading_status = "not_applicable"
            answer.subjective_grading_summary = ""
            answer.subjective_grading_result = {}
            answer.subjective_graded_at = None
            answer.subjective_grading_error = ""
            answer.subjective_answer_mode = "text"
            answer.subjective_ocr_text = ""
            answer.subjective_ocr_status = "not_applicable"
            answer.subjective_ocr_warnings = []
            answer.subjective_ocr_error = ""
            answer.subjective_ocr_processed_at = None
            answer.saved_at = now_utc()
            db.add(answer)
            if is_correct:
                objective_score += item.score
            continue

        if not answer_type_uses_formula_submission(question.answer_type):
            continue

        objective_total_score += item.score
        if not answer:
            answer = ExamSessionAnswer(session_id=session.id, question_uid=item.question_uid)
        scoring_result = build_blank_scoring_result(
            question=question,
            grading_rubric=question.grading_rubric or {},
            answer_text=str(answer.subjective_answer or "").strip(),
            item_score=int(item.score or 0),
        )
        awarded_score = int(scoring_result.get("awardedScore") or 0)
        match_status = str(scoring_result.get("extension", {}).get("matchStatus") or "").strip()
        answer.selected_option = ""
        answer.subjective_answer_mode = "text"
        answer.subjective_answer_attachment = {}
        answer.subjective_ocr_text = ""
        answer.subjective_ocr_status = "not_applicable"
        answer.subjective_ocr_warnings = []
        answer.subjective_ocr_error = ""
        answer.subjective_ocr_processed_at = None
        answer.is_correct = match_status == "matched"
        answer.score_awarded = awarded_score
        answer.subjective_grading_status = "not_applicable"
        answer.subjective_grading_summary = str(scoring_result.get("summary") or "").strip()
        answer.subjective_grading_result = scoring_result
        answer.subjective_graded_at = now_utc()
        answer.subjective_grading_error = ""
        answer.saved_at = now_utc()
        db.add(answer)
        if awarded_score > 0:
            objective_score += awarded_score

    prepare_subjective_grading_for_session(db, session, bundle.items, bundle.question_map)

    session.status = status
    session.submitted_at = now_utc()
    session.objective_score = objective_score
    session.objective_total_score = objective_total_score
    refresh_session_metric_snapshots(db, session)
    db.add(session)
    db.commit()
    db.refresh(session)
    if status == "submitted" and session.mode == "year_full":
        bridge_result = record_mock_exam_submission_from_api(db, session=session)
        if bridge_result.get("matched"):
            db.commit()
            db.refresh(session)
    publish_exam_session_event(db, session.id, event="session_updated")
    return session


def abandon_session(db: Session, session: ExamSession) -> ExamSession:
    session.status = "abandoned"
    session.submitted_at = now_utc()
    db.add(session)
    db.commit()
    db.refresh(session)
    publish_exam_session_event(db, session.id, event="session_updated")
    return session


def expire_session_if_needed(db: Session, session: ExamSession) -> None:
    if session.status != "in_progress":
        return
    expires_at = as_utc(session.expires_at)
    if expires_at and expires_at > now_utc():
        return
    finalize_session(db, session, status="expired")


def expire_user_in_progress_sessions(db: Session, user_id: int, exam_code: str | None = None) -> list[ExamSession]:
    query = (
        select(ExamSession)
        .where(ExamSession.user_id == user_id, ExamSession.status == "in_progress")
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    )
    if exam_code is not None:
        query = query.where(ExamSession.exam_code == exam_code)
    sessions = db.scalars(query).all()
    for session in sessions:
        expire_session_if_needed(db, session)
    return sessions


def create_exam_session(
    db: Session,
    *,
    user: User,
    exam_code: str,
    mode: str,
    year: int,
) -> dict:
    normalized_mode = str(mode or "").strip() or "year_full"
    if normalized_mode not in ALLOWED_EXAM_MODES:
        raise ValidationError("暂不支持的考试模式")
    exam_definition = require_exam_definition(exam_code)

    expire_user_in_progress_sessions(db, user.id, exam_definition.code)
    existing = db.scalar(
        select(ExamSession)
        .where(
            ExamSession.user_id == user.id,
            ExamSession.exam_code == exam_definition.code,
            ExamSession.status == "in_progress",
        )
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    )
    if existing and existing.status == "in_progress":
        raise ConflictError({"message": "已有未完成考试", "sessionId": existing.id, "reason": "resume_session"})

    latest_same_year_session = db.scalar(
        select(ExamSession)
        .where(
            ExamSession.user_id == user.id,
            ExamSession.exam_code == exam_definition.code,
            ExamSession.year == year,
            ExamSession.status.in_(FINISHED_SESSION_STATUSES),
        )
        .order_by(ExamSession.submitted_at.desc(), ExamSession.id.desc())
    )
    if latest_same_year_session:
        metric_map = build_session_metric_map(db, [latest_same_year_session])
        latest_metrics = metric_map.get(latest_same_year_session.id, {})
        if not bool(latest_metrics.get("finalScoreReady")):
            raise ConflictError(
                {
                    "message": "该年份上一轮主观题仍在批改中，请等待结果更新后再开始下一轮。",
                    "sessionId": latest_same_year_session.id,
                    "reason": "view_result",
                }
            )
        if latest_same_year_session.reviewed_at is None:
            raise ConflictError(
                {
                    "message": "该年份上一轮结果已生成，请先完成复盘后再开始下一轮。",
                    "sessionId": latest_same_year_session.id,
                    "reason": "review_required",
                }
            )

    questions = db.scalars(
        select(Question)
        .where(Question.exam_code == exam_definition.code, Question.year == year)
        .order_by(Question.question_id.asc(), Question.id.asc())
    ).all()
    if not questions:
        raise NotFoundError("该年份暂无可用题目")

    finished_same_year_sessions = db.scalars(
        select(ExamSession)
        .where(
            ExamSession.user_id == user.id,
            ExamSession.exam_code == exam_definition.code,
            ExamSession.year == year,
            ExamSession.status.in_(FINISHED_SESSION_STATUSES),
        )
        .order_by(ExamSession.submitted_at.desc(), ExamSession.id.desc())
    ).all()
    duration_plan = build_duration_recommendation(
        round_no=len(finished_same_year_sessions) + 1,
        recent_sessions=finished_same_year_sessions,
        standard_duration_minutes=exam_definition.standard_duration_minutes,
    )
    duration_minutes = duration_plan["recommendedDurationMinutes"]
    started_at = now_utc()
    session = ExamSession(
        user_id=user.id,
        exam_code=exam_definition.code,
        mode=normalized_mode,
        year=year,
        status="in_progress",
        duration_minutes=duration_minutes,
        standard_duration_minutes=exam_definition.standard_duration_minutes,
        round_no=duration_plan["roundNo"],
        duration_source=DURATION_SOURCE_DYNAMIC_V2,
        duration_version=DURATION_VERSION_V2,
        duration_snapshot=duration_plan["durationSnapshot"],
        previous_session_id=duration_plan["previousSessionId"],
        started_at=started_at,
        expires_at=started_at + timedelta(minutes=duration_minutes),
    )
    db.add(session)
    db.flush()

    items: list[ExamSessionItem] = []
    for index, question in enumerate(questions, start=1):
        items.append(
            ExamSessionItem(
                session_id=session.id,
                question_uid=question.question_uid,
                year=question.year,
                question_id=question.question_id,
                order_no=index,
                section=question.section,
                answer_type=question.answer_type,
                question_type=question.question_type,
                score=score_question_item(question),
            )
        )

    db.add_all(items)
    db.commit()
    db.refresh(session)

    return {
        "session": serialize_exam_session(session),
        "items": [serialize_exam_item(item, question) for item, question in zip(items, questions, strict=False)],
    }
