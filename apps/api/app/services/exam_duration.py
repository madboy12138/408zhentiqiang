from __future__ import annotations

from datetime import UTC, datetime

from app.models import ExamSession

STANDARD_DURATION_MINUTES = 180
DURATION_SOURCE_DYNAMIC_V1 = "dynamic_v1"
DURATION_VERSION_V1 = "v1"
FINISHED_SESSION_STATUSES = ("submitted", "expired")

PROTECTION_FINAL_ACCURACY_THRESHOLD = 60.0
PROTECTION_COMPLETION_RATE_THRESHOLD = 70.0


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


def is_answered_exam_item(question_type: str, answer: object | None) -> bool:
    if answer is None:
        return False
    normalized_type = str(question_type or "").strip()
    if normalized_type == "choice":
        return bool(str(getattr(answer, "selected_option", "") or "").strip())
    return bool(str(getattr(answer, "subjective_answer", "") or "").strip()) or answer_has_attachment(answer)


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


def build_reason_summary(
    *,
    round_no: int,
    protection_triggered: bool,
    protection_reasons: list[str],
) -> str:
    completed_rounds = max(int(round_no or 1) - 1, 0)
    if round_no <= 1:
        return "这是你在该年份的首轮整卷训练，本轮使用标准 180 分钟。"

    if not protection_triggered:
        return (
            f"你已完成 {completed_rounds} 轮训练，上一轮正确率和完成率达标，"
            f"本轮进入第 {round_no} 轮压时。"
        )

    if len(protection_reasons) >= 2:
        return (
            f"你已完成 {completed_rounds} 轮训练，但上一轮正确率和完成率未达标，"
            "本轮暂不压时，恢复标准 180 分钟。"
        )
    if protection_reasons and protection_reasons[0] == "PROTECTION_FINAL_ACCURACY":
        return (
            f"你已完成 {completed_rounds} 轮训练，但上一轮正确率未达标，"
            "本轮暂不压时，恢复标准 180 分钟。"
        )
    return (
        f"你已完成 {completed_rounds} 轮训练，但上一轮完成率未达标，"
        "本轮暂不压时，恢复标准 180 分钟。"
    )


def build_duration_recommendation(*, round_no: int, previous_session: ExamSession | None) -> dict:
    normalized_round = max(int(round_no or 1), 1)
    base_round_factor = resolve_round_factor(normalized_round)
    previous_metrics = build_previous_session_metrics(previous_session)

    protection_reasons: list[str] = []
    if normalized_round > 1 and previous_metrics:
        if previous_metrics["finalAccuracy"] < PROTECTION_FINAL_ACCURACY_THRESHOLD:
            protection_reasons.append("PROTECTION_FINAL_ACCURACY")
        if previous_metrics["completionRate"] < PROTECTION_COMPLETION_RATE_THRESHOLD:
            protection_reasons.append("PROTECTION_COMPLETION_RATE")

    protection_triggered = bool(protection_reasons)
    applied_round_factor = 1.0 if protection_triggered else base_round_factor
    recommended_duration_minutes = int(round(STANDARD_DURATION_MINUTES * applied_round_factor))

    round_reason_code = "ROUND_4_PLUS" if normalized_round >= 4 else f"ROUND_{normalized_round}"
    reason_codes = [round_reason_code, *protection_reasons]
    duration_snapshot = {
        "reasonSummary": build_reason_summary(
            round_no=normalized_round,
            protection_triggered=protection_triggered,
            protection_reasons=protection_reasons,
        ),
        "reasonCodes": reason_codes,
        "roundNo": normalized_round,
        "standardDurationMinutes": STANDARD_DURATION_MINUTES,
        "recommendedDurationMinutes": recommended_duration_minutes,
        "protectionTriggered": protection_triggered,
        "roundFactor": round(applied_round_factor, 2),
        "basedOnSessionId": int(previous_session.id) if previous_session else None,
        "basedOnMetrics": previous_metrics or {},
    }

    return {
        "standardDurationMinutes": STANDARD_DURATION_MINUTES,
        "recommendedDurationMinutes": recommended_duration_minutes,
        "durationSource": DURATION_SOURCE_DYNAMIC_V1,
        "durationVersion": DURATION_VERSION_V1,
        "roundNo": normalized_round,
        "previousSessionId": int(previous_session.id) if previous_session else None,
        "durationSnapshot": duration_snapshot,
        "durationRecommendation": {
            "standardDurationMinutes": STANDARD_DURATION_MINUTES,
            "recommendedDurationMinutes": recommended_duration_minutes,
            "durationVersion": DURATION_VERSION_V1,
            "reasonSummary": duration_snapshot["reasonSummary"],
            "protectionTriggered": protection_triggered,
            "snapshot": duration_snapshot,
        },
    }
