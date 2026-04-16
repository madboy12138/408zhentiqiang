from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExamSession, User
from app.services.exam_serializers import now_utc, serialize_exam_answer, serialize_exam_item, serialize_exam_session
from app.services.exam_stats import build_exam_stats_payload, build_session_metric_map
from app.services.learning_stats_service import build_overview_stats
from app.services.subjective_grading_service import queue_subjective_grading_for_session
from .lifecycle import expire_user_in_progress_sessions
from .shared import load_session_bundle, resolve_session_or_404


def build_exam_detail_payload(db: Session, session: ExamSession) -> dict:
    bundle = load_session_bundle(db, session)
    return {
        "session": serialize_exam_session(session),
        "items": [serialize_exam_item(item, bundle.question_map.get(item.question_uid)) for item in bundle.items],
        "answers": [serialize_exam_answer(answer) for answer in bundle.answers],
        "serverNow": now_utc(),
    }


def get_current_exam_session_payload(db: Session, *, user: User, exam_code: str, expire_sessions: bool = True) -> dict:
    if expire_sessions:
        expire_user_in_progress_sessions(db, user.id, exam_code)
    session = db.scalar(
        select(ExamSession)
        .where(
            ExamSession.user_id == user.id,
            ExamSession.exam_code == exam_code,
            ExamSession.status == "in_progress",
        )
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    )
    return {"session": serialize_exam_session(session) if session else None}


def get_exam_session_detail_payload(db: Session, *, user: User, exam_code: str, session_id: int) -> dict:
    session = resolve_session_or_404(db, session_id, user, exam_code)
    return build_exam_detail_payload(db, session)


def _list_exam_history_sessions(db: Session, *, user: User, exam_code: str, expire_sessions: bool = True) -> list[ExamSession]:
    if expire_sessions:
        expire_user_in_progress_sessions(db, user.id, exam_code)
    return db.scalars(
        select(ExamSession)
        .where(ExamSession.user_id == user.id, ExamSession.exam_code == exam_code)
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    ).all()


def _serialize_exam_history_sessions(db: Session, sessions: list[ExamSession]) -> list[dict]:
    metric_map = build_session_metric_map(db, sessions)
    for session in sessions:
        metrics = metric_map.get(session.id, {})
        if session.status not in {"submitted", "expired"}:
            continue
        subjective_total = int(metrics.get("subjectiveTotalCount") or 0)
        subjective_pending = int(metrics.get("subjectivePendingCount") or 0)
        subjective_processing = int(metrics.get("subjectiveProcessingCount") or 0)
        subjective_failed = int(metrics.get("subjectiveFailedCount") or 0)
        subjective_graded = int(metrics.get("subjectiveGradedCount") or 0)
        unresolved_subjective_count = subjective_total - subjective_failed - subjective_graded
        if subjective_pending > 0 or subjective_processing > 0 or unresolved_subjective_count > 0:
            queue_subjective_grading_for_session(int(session.id))
    return [
        serialize_exam_session(
            session,
            used_minutes=None if session.status == "in_progress" else metric_map.get(session.id, {}).get("usedMinutes"),
            answered_count=metric_map.get(session.id, {}).get("answeredCount"),
            total_count=metric_map.get(session.id, {}).get("totalCount"),
            subjective_answered_count=metric_map.get(session.id, {}).get("subjectiveAnsweredCount"),
            subjective_total_count=metric_map.get(session.id, {}).get("subjectiveTotalCount"),
            subjective_awarded_score=metric_map.get(session.id, {}).get("subjectiveAwardedScore"),
            subjective_total_score=metric_map.get(session.id, {}).get("subjectiveTotalScore"),
            subjective_graded_count=metric_map.get(session.id, {}).get("subjectiveGradedCount"),
            subjective_failed_count=metric_map.get(session.id, {}).get("subjectiveFailedCount"),
            subjective_pending_count=metric_map.get(session.id, {}).get("subjectivePendingCount"),
            subjective_processing_count=metric_map.get(session.id, {}).get("subjectiveProcessingCount"),
            final_total_score=metric_map.get(session.id, {}).get("finalTotalScore"),
            final_total_possible=metric_map.get(session.id, {}).get("finalTotalPossible"),
            final_score_ready=metric_map.get(session.id, {}).get("finalScoreReady"),
        )
        for session in sessions
    ]


def list_exam_history_payload(db: Session, *, user: User, exam_code: str, expire_sessions: bool = True) -> dict:
    sessions = _list_exam_history_sessions(db, user=user, exam_code=exam_code, expire_sessions=expire_sessions)
    return {"items": _serialize_exam_history_sessions(db, sessions)}


def get_exam_landing_payload(db: Session, *, user: User, exam_code: str) -> dict:
    expire_user_in_progress_sessions(db, user.id, exam_code)
    current_session = get_current_exam_session_payload(db, user=user, exam_code=exam_code, expire_sessions=False)["session"]
    history_sessions = _list_exam_history_sessions(db, user=user, exam_code=exam_code, expire_sessions=False)
    return {
        "currentSession": current_session,
        "historyItems": _serialize_exam_history_sessions(db, history_sessions),
        "examStats": build_exam_stats_payload(db, int(user.id), exam_code),
        "overviewStats": build_overview_stats(db, user=user, exam_code=exam_code),
    }
