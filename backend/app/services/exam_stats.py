from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExamSession, ExamSessionAnswer, ExamSessionItem


FINISHED_SESSION_STATUSES = ("submitted", "expired")


def calculate_accuracy(score: int, total: int) -> float:
    if not total:
        return 0.0
    return round((score / total) * 100, 1)


def normalize_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def calculate_used_minutes(started_at: datetime | None, submitted_at: datetime | None, fallback_minutes: int = 0) -> int:
    started = normalize_utc(started_at)
    ended = normalize_utc(submitted_at)
    if not started or not ended:
        return max(int(fallback_minutes or 0), 0)

    elapsed_seconds = max((ended - started).total_seconds(), 0)
    if elapsed_seconds <= 0:
        return max(int(fallback_minutes or 0), 0)

    return max(int((elapsed_seconds + 59) // 60), 1)


def calculate_recent_delta(values: list[float]) -> float:
    if len(values) >= 4:
        midpoint = min(3, len(values) // 2)
        recent = values[:midpoint]
        previous = values[midpoint : midpoint * 2]
        if previous:
            return round(sum(recent) / len(recent) - sum(previous) / len(previous), 1)
    if len(values) >= 2:
        return round(values[0] - values[1], 1)
    return 0.0


def build_session_metric_map(db: Session, sessions: list[ExamSession]) -> dict[int, dict]:
    if not sessions:
        return {}

    session_ids = [session.id for session in sessions]
    items = db.scalars(select(ExamSessionItem).where(ExamSessionItem.session_id.in_(session_ids))).all()
    answers = db.scalars(select(ExamSessionAnswer).where(ExamSessionAnswer.session_id.in_(session_ids))).all()

    subjective_question_uids: dict[int, set[str]] = defaultdict(set)
    for item in items:
        if item.question_type == "subjective":
            subjective_question_uids[item.session_id].add(item.question_uid)

    answered_subjective_uids: dict[int, set[str]] = defaultdict(set)
    for answer in answers:
        if str(answer.subjective_answer or "").strip():
            answered_subjective_uids[answer.session_id].add(answer.question_uid)

    metrics: dict[int, dict] = {}
    for session in sessions:
        total_subjective = len(subjective_question_uids.get(session.id, set()))
        answered_subjective = len(subjective_question_uids.get(session.id, set()) & answered_subjective_uids.get(session.id, set()))
        used_minutes = calculate_used_minutes(
            session.started_at,
            session.submitted_at,
            session.duration_minutes if session.status == "expired" else 0,
        )
        metrics[session.id] = {
            "usedMinutes": used_minutes,
            "objectiveAccuracy": calculate_accuracy(session.objective_score, session.objective_total_score),
            "subjectiveAnsweredCount": answered_subjective,
            "subjectiveTotalCount": total_subjective,
        }

    return metrics


def build_empty_exam_stats_payload() -> dict:
    return {
        "overall": {
            "endedSessionCount": 0,
            "submittedSessionCount": 0,
            "expiredSessionCount": 0,
            "averageObjectiveScore": 0.0,
            "averageObjectiveAccuracy": 0.0,
            "averageDurationMinutes": 0.0,
            "bestObjectiveScore": 0,
            "bestObjectiveTotalScore": 0,
            "bestYear": 0,
            "latestObjectiveScore": 0,
            "latestObjectiveTotalScore": 0,
            "latestYear": 0,
            "latestSubmittedAt": None,
            "latestUsedMinutes": 0,
            "recentTrendDelta": 0.0,
        },
        "years": [],
        "trend": [],
    }


def build_exam_stats_payload(db: Session, user_id: int) -> dict:
    sessions = db.scalars(
        select(ExamSession)
        .where(
            ExamSession.user_id == user_id,
            ExamSession.status.in_(FINISHED_SESSION_STATUSES),
        )
        .order_by(ExamSession.submitted_at.desc(), ExamSession.id.desc())
    ).all()

    if not sessions:
        return build_empty_exam_stats_payload()

    metric_map = build_session_metric_map(db, sessions)
    submitted_count = sum(1 for session in sessions if session.status == "submitted")
    expired_count = sum(1 for session in sessions if session.status == "expired")
    average_score = round(sum(session.objective_score for session in sessions) / len(sessions), 1)
    average_accuracy = round(
        sum(calculate_accuracy(session.objective_score, session.objective_total_score) for session in sessions) / len(sessions), 1
    )
    average_duration_minutes = round(
        sum(metric_map.get(session.id, {}).get("usedMinutes", 0) for session in sessions) / len(sessions), 1
    )
    best_session = max(
        sessions,
        key=lambda session: (
            calculate_accuracy(session.objective_score, session.objective_total_score),
            session.objective_score,
            session.id,
        ),
    )
    latest_session = sessions[0]
    recent_delta = calculate_recent_delta([float(session.objective_score or 0) for session in sessions])

    year_buckets: dict[int, list[ExamSession]] = defaultdict(list)
    for session in sessions:
        year_buckets[session.year].append(session)

    years_payload = []
    for year in sorted(year_buckets.keys(), reverse=True):
        year_sessions = year_buckets[year]
        latest_year_session = year_sessions[0]
        best_year_session = max(
            year_sessions,
            key=lambda session: (
                calculate_accuracy(session.objective_score, session.objective_total_score),
                session.objective_score,
                session.id,
            ),
        )
        years_payload.append(
            {
                "year": year,
                "attemptCount": len(year_sessions),
                "submittedCount": sum(1 for session in year_sessions if session.status == "submitted"),
                "expiredCount": sum(1 for session in year_sessions if session.status == "expired"),
                "averageObjectiveScore": round(
                    sum(session.objective_score for session in year_sessions) / len(year_sessions), 1
                ),
                "averageObjectiveAccuracy": round(
                    sum(calculate_accuracy(session.objective_score, session.objective_total_score) for session in year_sessions)
                    / len(year_sessions),
                    1,
                ),
                "bestObjectiveScore": best_year_session.objective_score,
                "bestObjectiveTotalScore": best_year_session.objective_total_score,
                "latestObjectiveScore": latest_year_session.objective_score,
                "latestObjectiveTotalScore": latest_year_session.objective_total_score,
                "latestStatus": latest_year_session.status,
                "latestSubmittedAt": latest_year_session.submitted_at,
                "averageDurationMinutes": round(
                    sum(metric_map.get(session.id, {}).get("usedMinutes", 0) for session in year_sessions) / len(year_sessions),
                    1,
                ),
                "latestUsedMinutes": metric_map.get(latest_year_session.id, {}).get("usedMinutes", 0),
                "latestSubjectiveAnsweredCount": metric_map.get(latest_year_session.id, {}).get("subjectiveAnsweredCount", 0),
                "latestSubjectiveTotalCount": metric_map.get(latest_year_session.id, {}).get("subjectiveTotalCount", 0),
                "averageSubjectiveAnsweredCount": round(
                    sum(metric_map.get(session.id, {}).get("subjectiveAnsweredCount", 0) for session in year_sessions)
                    / len(year_sessions),
                    1,
                ),
                "averageSubjectiveTotalCount": round(
                    sum(metric_map.get(session.id, {}).get("subjectiveTotalCount", 0) for session in year_sessions)
                    / len(year_sessions),
                    1,
                ),
                "trendDelta": calculate_recent_delta([float(session.objective_score or 0) for session in year_sessions]),
            }
        )

    trend_payload = [
        {
            "sessionId": session.id,
            "year": session.year,
            "status": session.status,
            "objectiveScore": session.objective_score,
            "objectiveTotalScore": session.objective_total_score,
            "objectiveAccuracy": metric_map.get(session.id, {}).get("objectiveAccuracy", 0.0),
            "submittedAt": session.submitted_at,
            "usedMinutes": metric_map.get(session.id, {}).get("usedMinutes", 0),
            "subjectiveAnsweredCount": metric_map.get(session.id, {}).get("subjectiveAnsweredCount", 0),
            "subjectiveTotalCount": metric_map.get(session.id, {}).get("subjectiveTotalCount", 0),
        }
        for session in sessions[:8]
    ]

    return {
        "overall": {
            "endedSessionCount": len(sessions),
            "submittedSessionCount": submitted_count,
            "expiredSessionCount": expired_count,
            "averageObjectiveScore": average_score,
            "averageObjectiveAccuracy": average_accuracy,
            "averageDurationMinutes": average_duration_minutes,
            "bestObjectiveScore": best_session.objective_score,
            "bestObjectiveTotalScore": best_session.objective_total_score,
            "bestYear": best_session.year,
            "latestObjectiveScore": latest_session.objective_score,
            "latestObjectiveTotalScore": latest_session.objective_total_score,
            "latestYear": latest_session.year,
            "latestSubmittedAt": latest_session.submitted_at,
            "latestUsedMinutes": metric_map.get(latest_session.id, {}).get("usedMinutes", 0),
            "recentTrendDelta": recent_delta,
        },
        "years": years_payload,
        "trend": trend_payload,
    }
