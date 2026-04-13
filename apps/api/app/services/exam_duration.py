from __future__ import annotations

from datetime import UTC, datetime

from app.core.exam_fields import answer_type_uses_option_selection
from app.models import ExamSession

STANDARD_DURATION_MINUTES = 180
DURATION_SOURCE_DYNAMIC_V2 = "dynamic_v2"
DURATION_VERSION_V2 = "v2"
FINISHED_SESSION_STATUSES = ("submitted", "expired")

WEAK_FINAL_ACCURACY_THRESHOLD = 70.0
WEAK_COMPLETION_RATE_THRESHOLD = 80.0
STRONG_FINAL_ACCURACY_THRESHOLD = 85.0
STRONG_COMPLETION_RATE_THRESHOLD = 95.0
RECENT_SESSION_SAMPLE_SIZE = 3


def resolve_round_factor(round_no: int) -> float:
    normalized_round = max(int(round_no or 1), 1)
    if normalized_round == 1:
        return 1.0
    if normalized_round == 2:
        return 0.92
    if normalized_round == 3:
        return 0.85
    return 0.78


def answer_has_attachment(answer: object) -> bool:
    attachment = getattr(answer, "subjective_answer_attachment", None)
    if not isinstance(attachment, dict):
        return False
    return bool(str(attachment.get("url") or "").strip())


def is_answered_exam_item(answer_type_or_kind: str, answer: object | None) -> bool:
    if answer is None:
        return False
    normalized_type = str(answer_type_or_kind or "").strip().lower()
    if normalized_type == "choice" or answer_type_uses_option_selection(normalized_type):
        return bool(str(getattr(answer, "selected_option", "") or "").strip())
    answer_mode = str(getattr(answer, "subjective_answer_mode", "") or "text").strip() or "text"
    if answer_mode == "image":
        return answer_has_attachment(answer)
    return bool(str(getattr(answer, "subjective_answer", "") or "").strip())


def calculate_percentage(numerator: float, denominator: float, *, digits: int = 1) -> float:
    if not denominator:
        return 0.0
    return round((float(numerator) / float(denominator)) * 100, digits)


def calculate_completion_rate(answered_count: int, total_count: int) -> float:
    return calculate_percentage(answered_count, total_count, digits=1)


def calculate_final_accuracy(final_total_score: int | None, final_total_possible: int | None) -> float | None:
    if final_total_score is None:
        return None
    if not final_total_possible:
        return 0.0
    return calculate_percentage(final_total_score, final_total_possible, digits=1)


def calculate_speed_ratio(used_minutes: int, assigned_duration_minutes: int) -> float:
    if not assigned_duration_minutes:
        return 0.0
    return round(float(used_minutes or 0) / float(assigned_duration_minutes), 2)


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


def build_previous_session_metrics(session: ExamSession | None) -> dict | None:
    if not session:
        return None

    final_accuracy = session.final_accuracy_snapshot
    completion_rate = session.completion_rate_snapshot
    speed_ratio = session.speed_ratio_snapshot
    if final_accuracy is None or completion_rate is None or speed_ratio is None:
        return None

    resolved_used_minutes = calculate_used_minutes(
        session.started_at,
        session.submitted_at,
        int(session.duration_minutes or 0) if session.status == "expired" else 0,
    )

    return {
        "finalAccuracy": round(float(final_accuracy), 1),
        "completionRate": round(float(completion_rate), 1),
        "usedMinutes": resolved_used_minutes,
        "speedRatio": round(float(speed_ratio), 2),
    }


def build_recent_session_metrics(sessions: list[ExamSession] | None) -> dict:
    normalized_sessions = list(sessions or [])[:RECENT_SESSION_SAMPLE_SIZE]
    if not normalized_sessions:
        return {
            "averageUsedMinutes": None,
            "sampleSize": 0,
        }

    used_minutes_values = [
        calculate_used_minutes(
            session.started_at,
            session.submitted_at,
            int(session.duration_minutes or 0) if session.status == "expired" else 0,
        )
        for session in normalized_sessions
    ]
    return {
        "averageUsedMinutes": round(sum(used_minutes_values) / len(used_minutes_values), 1),
        "sampleSize": len(used_minutes_values),
    }


def resolve_performance_factor(metrics: dict | None) -> dict:
    if not metrics:
        return {
            "performanceFactor": 1.0,
            "performanceLevel": "neutral",
            "reasonCodes": ["PERFORMANCE_NEUTRAL"],
            "protectionTriggered": False,
        }

    final_accuracy = float(metrics.get("finalAccuracy") or 0.0)
    completion_rate = float(metrics.get("completionRate") or 0.0)

    if final_accuracy < WEAK_FINAL_ACCURACY_THRESHOLD or completion_rate < WEAK_COMPLETION_RATE_THRESHOLD:
        reason_codes = ["PERFORMANCE_WEAK"]
        if final_accuracy < WEAK_FINAL_ACCURACY_THRESHOLD:
            reason_codes.append("LOW_FINAL_ACCURACY")
        if completion_rate < WEAK_COMPLETION_RATE_THRESHOLD:
            reason_codes.append("LOW_COMPLETION_RATE")
        return {
            "performanceFactor": 1.05,
            "performanceLevel": "weak",
            "reasonCodes": reason_codes,
            "protectionTriggered": True,
        }

    if final_accuracy >= STRONG_FINAL_ACCURACY_THRESHOLD and completion_rate >= STRONG_COMPLETION_RATE_THRESHOLD:
        return {
            "performanceFactor": 0.95,
            "performanceLevel": "strong",
            "reasonCodes": ["PERFORMANCE_STRONG"],
            "protectionTriggered": False,
        }

    return {
        "performanceFactor": 1.0,
        "performanceLevel": "neutral",
        "reasonCodes": ["PERFORMANCE_NEUTRAL"],
        "protectionTriggered": False,
    }


def build_reason_summary(
    *,
    round_no: int,
    performance_level: str,
    has_previous_metrics: bool,
) -> str:
    completed_rounds = max(int(round_no or 1) - 1, 0)
    if round_no <= 1:
        return "这是你在该年份的首轮整卷训练，本轮使用标准 180 分钟。"

    if not has_previous_metrics:
        return (
            f"你已完成 {completed_rounds} 轮训练，当前缺少上一轮完整表现快照，"
            f"本轮按第 {round_no} 轮节奏训练。"
        )

    if performance_level == "strong":
        return (
            f"你已完成 {completed_rounds} 轮训练，上一轮正确率和完成率表现突出，"
            f"本轮按第 {round_no} 轮节奏继续压时。"
        )

    if performance_level == "weak":
        return (
            f"你已完成 {completed_rounds} 轮训练，但上一轮表现偏弱，"
            f"本轮在第 {round_no} 轮基础上小幅放宽时间。"
        )

    return (
        f"你已完成 {completed_rounds} 轮训练，上一轮表现稳定，"
        f"本轮按第 {round_no} 轮节奏训练。"
    )


def build_duration_recommendation(
    *,
    round_no: int,
    recent_sessions: list[ExamSession] | None = None,
    standard_duration_minutes: int | None = None,
) -> dict:
    normalized_round = max(int(round_no or 1), 1)
    normalized_sessions = list(recent_sessions or [])
    previous_session = normalized_sessions[0] if normalized_sessions else None
    resolved_standard_duration = max(int(standard_duration_minutes or STANDARD_DURATION_MINUTES), 1)
    round_factor = resolve_round_factor(normalized_round)
    previous_metrics = build_previous_session_metrics(previous_session)
    performance_config = resolve_performance_factor(previous_metrics)
    performance_factor = float(performance_config["performanceFactor"])
    recommended_duration_minutes = int(round(resolved_standard_duration * round_factor * performance_factor))
    round_reason_code = "ROUND_4_PLUS" if normalized_round >= 4 else f"ROUND_{normalized_round}"
    reason_codes = [round_reason_code, *performance_config["reasonCodes"]]
    duration_snapshot = {
        "reasonSummary": build_reason_summary(
            round_no=normalized_round,
            performance_level=str(performance_config["performanceLevel"]),
            has_previous_metrics=bool(previous_metrics),
        ),
        "reasonCodes": reason_codes,
        "roundNo": normalized_round,
        "standardDurationMinutes": resolved_standard_duration,
        "recommendedDurationMinutes": recommended_duration_minutes,
        "protectionTriggered": bool(performance_config["protectionTriggered"]),
        "roundFactor": round(round_factor, 2),
        "performanceFactor": round(performance_factor, 2),
        "performanceLevel": str(performance_config["performanceLevel"]),
        "basedOnSessionId": int(previous_session.id) if previous_session else None,
        "basedOnMetrics": previous_metrics or {},
        "recentMetrics": build_recent_session_metrics(normalized_sessions),
    }

    return {
        "standardDurationMinutes": resolved_standard_duration,
        "recommendedDurationMinutes": recommended_duration_minutes,
        "durationSource": DURATION_SOURCE_DYNAMIC_V2,
        "durationVersion": DURATION_VERSION_V2,
        "roundNo": normalized_round,
        "previousSessionId": int(previous_session.id) if previous_session else None,
        "durationSnapshot": duration_snapshot,
        "durationRecommendation": {
            "standardDurationMinutes": STANDARD_DURATION_MINUTES,
            "recommendedDurationMinutes": recommended_duration_minutes,
            "durationVersion": DURATION_VERSION_V2,
            "reasonSummary": duration_snapshot["reasonSummary"],
            "protectionTriggered": bool(performance_config["protectionTriggered"]),
            "snapshot": duration_snapshot,
        },
    }
