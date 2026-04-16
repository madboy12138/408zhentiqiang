from __future__ import annotations


def _normalize_count(value: object) -> int:
    try:
        normalized = int(value or 0)
    except (TypeError, ValueError):
        return 0
    return normalized if normalized > 0 else 0


def resolve_exam_result_state(
    *,
    status: str,
    final_score_ready: bool,
    subjective_pending_count: int,
    subjective_processing_count: int,
    subjective_failed_count: int,
) -> str:
    normalized_status = str(status or "").strip()
    if normalized_status == "in_progress":
        return "in_progress"
    if normalized_status == "abandoned":
        return "abandoned"
    if bool(final_score_ready):
        return "finalized"
    if _normalize_count(subjective_failed_count) > 0:
        return "grading_failed"
    if _normalize_count(subjective_processing_count) > 0:
        return "grading_processing"
    if _normalize_count(subjective_pending_count) > 0:
        return "grading_pending"
    return "awaiting_final_score"


def resolve_exam_review_state(*, status: str, result_state: str, has_reviewed: bool) -> str:
    normalized_status = str(status or "").strip()
    if normalized_status in {"in_progress", "abandoned"}:
        return "unavailable"
    if str(result_state or "").strip() != "finalized":
        return "waiting_result"
    return "reviewed" if bool(has_reviewed) else "reviewable"


def resolve_exam_session_states(
    *,
    status: str,
    final_score_ready: bool,
    subjective_pending_count: int,
    subjective_processing_count: int,
    subjective_failed_count: int,
    has_reviewed: bool,
) -> dict[str, str]:
    result_state = resolve_exam_result_state(
        status=status,
        final_score_ready=final_score_ready,
        subjective_pending_count=subjective_pending_count,
        subjective_processing_count=subjective_processing_count,
        subjective_failed_count=subjective_failed_count,
    )
    return {
        "resultState": result_state,
        "reviewState": resolve_exam_review_state(
            status=status,
            result_state=result_state,
            has_reviewed=has_reviewed,
        ),
    }
