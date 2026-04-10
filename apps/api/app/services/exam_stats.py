"""整卷模考年度统计服务。"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExamSession, ExamSessionAnswer, ExamSessionItem, Question
from app.services.exam_duration import (
    FINISHED_SESSION_STATUSES,
    calculate_completion_rate,
    calculate_final_accuracy,
    calculate_percentage,
    calculate_speed_ratio,
    build_duration_recommendation,
    is_answered_exam_item,
)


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

    session_ids = [int(session.id) for session in sessions]
    items = db.scalars(select(ExamSessionItem).where(ExamSessionItem.session_id.in_(session_ids))).all()
    answers = db.scalars(select(ExamSessionAnswer).where(ExamSessionAnswer.session_id.in_(session_ids))).all()

    items_by_session: dict[int, list[ExamSessionItem]] = defaultdict(list)
    subjective_question_uids: dict[int, set[str]] = defaultdict(set)
    subjective_total_scores: dict[int, int] = defaultdict(int)
    for item in items:
        items_by_session[int(item.session_id)].append(item)
        if item.question_type == "subjective":
            subjective_question_uids[int(item.session_id)].add(item.question_uid)
            subjective_total_scores[int(item.session_id)] += int(item.score or 0)

    answer_map_by_session: dict[int, dict[str, ExamSessionAnswer]] = defaultdict(dict)
    answered_subjective_uids: dict[int, set[str]] = defaultdict(set)
    for answer in answers:
        session_id = int(answer.session_id)
        answer_map_by_session[session_id][answer.question_uid] = answer
        if is_answered_exam_item("subjective", answer):
            answered_subjective_uids[session_id].add(answer.question_uid)

    metrics: dict[int, dict] = {}
    for session in sessions:
        session_id = int(session.id)
        answer_map = answer_map_by_session.get(session_id, {})
        session_items = items_by_session.get(session_id, [])
        total_count = len(session_items)
        answered_count = sum(1 for item in session_items if is_answered_exam_item(item.question_type, answer_map.get(item.question_uid)))

        total_subjective = len(subjective_question_uids.get(session_id, set()))
        answered_subjective = len(subjective_question_uids.get(session_id, set()) & answered_subjective_uids.get(session_id, set()))
        subjective_awarded_score = 0
        subjective_graded_count = 0
        subjective_failed_count = 0
        subjective_pending_count = 0
        subjective_processing_count = 0
        for question_uid in subjective_question_uids.get(session_id, set()):
            answer = answer_map.get(question_uid)
            status = str(answer.subjective_grading_status if answer else "not_applicable").strip() or "not_applicable"
            subjective_awarded_score += int(answer.score_awarded or 0) if answer else 0
            if status == "graded":
                subjective_graded_count += 1
            elif status == "failed":
                subjective_failed_count += 1
            elif status == "processing":
                subjective_processing_count += 1
            elif status == "pending":
                subjective_pending_count += 1

        subjective_total_score = int(subjective_total_scores.get(session_id, 0))
        final_score_ready = total_subjective == 0 or (
            subjective_failed_count == 0 and subjective_pending_count == 0 and subjective_processing_count == 0
        )
        final_total_possible = int(session.objective_total_score or 0) + subjective_total_score
        final_total_score = int(session.objective_score or 0) + subjective_awarded_score if final_score_ready else None
        used_minutes = calculate_used_minutes(
            session.started_at,
            session.submitted_at,
            session.duration_minutes if session.status == "expired" else 0,
        )
        completion_rate = calculate_completion_rate(answered_count, total_count)
        final_accuracy = calculate_final_accuracy(final_total_score, final_total_possible) if final_score_ready else None
        speed_ratio = calculate_speed_ratio(used_minutes, int(session.duration_minutes or 0))

        metrics[session_id] = {
            "usedMinutes": used_minutes,
            "objectiveAccuracy": calculate_percentage(session.objective_score, session.objective_total_score, digits=1),
            "completionRate": completion_rate,
            "finalAccuracy": final_accuracy,
            "speedRatio": speed_ratio,
            "subjectiveAnsweredCount": answered_subjective,
            "subjectiveTotalCount": total_subjective,
            "subjectiveAwardedScore": subjective_awarded_score,
            "subjectiveTotalScore": subjective_total_score,
            "subjectiveGradedCount": subjective_graded_count,
            "subjectiveFailedCount": subjective_failed_count,
            "subjectivePendingCount": subjective_pending_count,
            "subjectiveProcessingCount": subjective_processing_count,
            "finalTotalScore": final_total_score,
            "finalTotalPossible": final_total_possible,
            "finalScoreReady": final_score_ready,
        }

    return metrics


def refresh_session_metric_snapshots(db: Session, session: ExamSession) -> dict:
    metric_map = build_session_metric_map(db, [session])
    metrics = metric_map.get(int(session.id), {})
    session.completion_rate_snapshot = metrics.get("completionRate")
    session.speed_ratio_snapshot = metrics.get("speedRatio")
    session.final_accuracy_snapshot = metrics.get("finalAccuracy") if metrics.get("finalScoreReady") else None
    db.add(session)
    return metrics


def build_empty_year_payload(year: int, duration_recommendation: dict) -> dict:
    return {
        "year": year,
        "attemptCount": 0,
        "submittedCount": 0,
        "expiredCount": 0,
        "averageObjectiveScore": 0.0,
        "averageObjectiveAccuracy": 0.0,
        "bestObjectiveScore": 0,
        "bestObjectiveTotalScore": 0,
        "latestObjectiveScore": 0,
        "latestObjectiveTotalScore": 0,
        "latestStatus": "",
        "latestSubmittedAt": None,
        "averageDurationMinutes": 0.0,
        "latestUsedMinutes": 0,
        "latestSubjectiveAnsweredCount": 0,
        "latestSubjectiveTotalCount": 0,
        "averageSubjectiveAnsweredCount": 0.0,
        "averageSubjectiveTotalCount": 0.0,
        "trendDelta": 0.0,
        "durationRecommendation": duration_recommendation,
    }


def build_empty_exam_stats_payload(available_years: list[int]) -> dict:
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
        "years": [
            build_empty_year_payload(
                year,
                build_duration_recommendation(round_no=1, previous_session=None)["durationRecommendation"],
            )
            for year in available_years
        ],
        "trend": [],
    }


def build_exam_stats_payload(db: Session, user_id: int) -> dict:
    sessions = db.scalars(
        select(ExamSession)
        .where(ExamSession.user_id == user_id, ExamSession.status.in_(FINISHED_SESSION_STATUSES))
        .order_by(ExamSession.submitted_at.desc(), ExamSession.id.desc())
    ).all()
    available_years = sorted(
        {
            *db.execute(select(Question.year).distinct()).scalars().all(),
            *(int(session.year) for session in sessions),
        },
        reverse=True,
    )

    if not sessions:
        return build_empty_exam_stats_payload(available_years)

    metric_map = build_session_metric_map(db, sessions)
    submitted_count = sum(1 for session in sessions if session.status == "submitted")
    expired_count = sum(1 for session in sessions if session.status == "expired")
    average_score = round(sum(session.objective_score for session in sessions) / len(sessions), 1)
    average_accuracy = round(
        sum(calculate_percentage(session.objective_score, session.objective_total_score, digits=1) for session in sessions)
        / len(sessions),
        1,
    )
    average_duration_minutes = round(
        sum(metric_map.get(int(session.id), {}).get("usedMinutes", 0) for session in sessions) / len(sessions),
        1,
    )
    best_session = max(
        sessions,
        key=lambda session: (
            calculate_percentage(session.objective_score, session.objective_total_score, digits=1),
            session.objective_score,
            session.id,
        ),
    )
    latest_session = sessions[0]
    recent_delta = calculate_recent_delta([float(session.objective_score or 0) for session in sessions])

    year_buckets: dict[int, list[ExamSession]] = defaultdict(list)
    for session in sessions:
        year_buckets[int(session.year)].append(session)

    years_payload = []
    for year in available_years:
        year_sessions = year_buckets.get(int(year), [])
        previous_session = year_sessions[0] if year_sessions else None
        duration_recommendation = build_duration_recommendation(
            round_no=len(year_sessions) + 1,
            previous_session=previous_session,
        )["durationRecommendation"]

        if not year_sessions:
            years_payload.append(build_empty_year_payload(year, duration_recommendation))
            continue

        latest_year_session = year_sessions[0]
        best_year_session = max(
            year_sessions,
            key=lambda session: (
                calculate_percentage(session.objective_score, session.objective_total_score, digits=1),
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
                "averageObjectiveScore": round(sum(session.objective_score for session in year_sessions) / len(year_sessions), 1),
                "averageObjectiveAccuracy": round(
                    sum(
                        calculate_percentage(session.objective_score, session.objective_total_score, digits=1)
                        for session in year_sessions
                    )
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
                    sum(metric_map.get(int(session.id), {}).get("usedMinutes", 0) for session in year_sessions)
                    / len(year_sessions),
                    1,
                ),
                "latestUsedMinutes": metric_map.get(int(latest_year_session.id), {}).get("usedMinutes", 0),
                "latestSubjectiveAnsweredCount": metric_map.get(int(latest_year_session.id), {}).get("subjectiveAnsweredCount", 0),
                "latestSubjectiveTotalCount": metric_map.get(int(latest_year_session.id), {}).get("subjectiveTotalCount", 0),
                "averageSubjectiveAnsweredCount": round(
                    sum(metric_map.get(int(session.id), {}).get("subjectiveAnsweredCount", 0) for session in year_sessions)
                    / len(year_sessions),
                    1,
                ),
                "averageSubjectiveTotalCount": round(
                    sum(metric_map.get(int(session.id), {}).get("subjectiveTotalCount", 0) for session in year_sessions)
                    / len(year_sessions),
                    1,
                ),
                "trendDelta": calculate_recent_delta([float(session.objective_score or 0) for session in year_sessions]),
                "durationRecommendation": duration_recommendation,
            }
        )

    trend_payload = [
        {
            "sessionId": session.id,
            "year": session.year,
            "status": session.status,
            "objectiveScore": session.objective_score,
            "objectiveTotalScore": session.objective_total_score,
            "objectiveAccuracy": metric_map.get(int(session.id), {}).get("objectiveAccuracy", 0.0),
            "submittedAt": session.submitted_at,
            "usedMinutes": metric_map.get(int(session.id), {}).get("usedMinutes", 0),
            "subjectiveAnsweredCount": metric_map.get(int(session.id), {}).get("subjectiveAnsweredCount", 0),
            "subjectiveTotalCount": metric_map.get(int(session.id), {}).get("subjectiveTotalCount", 0),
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
            "latestUsedMinutes": metric_map.get(int(latest_session.id), {}).get("usedMinutes", 0),
            "recentTrendDelta": recent_delta,
        },
        "years": years_payload,
        "trend": trend_payload,
    }
