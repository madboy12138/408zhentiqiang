"""整卷模考年度统计服务。

这里把已结束考试聚合成首页可直接消费的统计 payload，包括整体概览、
按年份分桶的数据，以及最近几场考试的趋势序列。
"""

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExamSession, ExamSessionAnswer, ExamSessionItem


FINISHED_SESSION_STATUSES = ("submitted", "expired")


def calculate_accuracy(score: int, total: int) -> float:
    """把分数转换为百分比正确率，统一保留 1 位小数。"""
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
    # 统一按“向上取整到分钟”计算耗时，避免 1 分钟内提交出现 0 分钟的展示。
    started = normalize_utc(started_at)
    ended = normalize_utc(submitted_at)
    if not started or not ended:
        return max(int(fallback_minutes or 0), 0)

    elapsed_seconds = max((ended - started).total_seconds(), 0)
    if elapsed_seconds <= 0:
        return max(int(fallback_minutes or 0), 0)

    return max(int((elapsed_seconds + 59) // 60), 1)


def calculate_recent_delta(values: list[float]) -> float:
    # 数据足够时比较“最近一段均值”和“前一段均值”，不足时退化为最近两次差值，
    # 让趋势既能平滑，又能在样本很少时给出直观反馈。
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
    subjective_total_scores: dict[int, int] = defaultdict(int)
    for item in items:
        if item.question_type == "subjective":
            subjective_question_uids[item.session_id].add(item.question_uid)
            subjective_total_scores[item.session_id] += int(item.score or 0)

    answered_subjective_uids: dict[int, set[str]] = defaultdict(set)
    subjective_answer_map: dict[int, dict[str, ExamSessionAnswer]] = defaultdict(dict)
    for answer in answers:
        subjective_answer_map[answer.session_id][answer.question_uid] = answer
        if str(answer.subjective_answer or "").strip():
            answered_subjective_uids[answer.session_id].add(answer.question_uid)

    metrics: dict[int, dict] = {}
    for session in sessions:
        # 主观题覆盖度按“题目集合交集”来算，而不是按答案行数计数，
        # 避免同一题重复保存把已答数量重复累计。
        total_subjective = len(subjective_question_uids.get(session.id, set()))
        answered_subjective = len(subjective_question_uids.get(session.id, set()) & answered_subjective_uids.get(session.id, set()))
        answer_map = subjective_answer_map.get(session.id, {})
        subjective_awarded_score = 0
        subjective_graded_count = 0
        subjective_failed_count = 0
        subjective_pending_count = 0
        subjective_processing_count = 0
        for question_uid in subjective_question_uids.get(session.id, set()):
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

        subjective_total_score = int(subjective_total_scores.get(session.id, 0))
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
        metrics[session.id] = {
            "usedMinutes": used_minutes,
            "objectiveAccuracy": calculate_accuracy(session.objective_score, session.objective_total_score),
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


def build_empty_exam_stats_payload() -> dict:
    """返回前端约定好的空统计骨架，避免新用户场景下额外判空。"""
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

    # sessions 已按提交时间倒序排列，后续 latest、trend 和每年 latest 都基于这份顺序。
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
        # 每个年份同时保留“最近一场”和“最佳一场”两个视角，
        # 前者用于首页当前状态，后者用于展示历史上限。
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
