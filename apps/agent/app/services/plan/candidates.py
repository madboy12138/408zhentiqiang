from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.core.time import now_utc
from app.models import PlanAdjustmentCandidate, PlanTask, StudyPlan
from app.services.plan.orchestrator import load_latest_plan_card


REVIEW_TASK_CANDIDATE_KIND = "review_task"
LOAD_REDUCTION_CANDIDATE_KIND = "load_reduction"

LOW_PRACTICE_SCORE_SOURCE = "plan_policy_low_practice_score"
WRONG_BOOK_BACKLOG_SOURCE = "plan_policy_wrong_book_backlog"
CONSECUTIVE_LOW_SCORE_SOURCE = "plan_policy_consecutive_low_score"
ROLLOVER_LOAD_REDUCTION_SOURCE = "plan_policy_rollover_load_reduction"

REVIEW_TASK_CANDIDATE_SOURCE = LOW_PRACTICE_SCORE_SOURCE
REVIEW_TASK_CANDIDATE_REF_TYPE = "practice_session"
REVIEW_TASK_CANDIDATE_SOURCES = frozenset(
    {
        LOW_PRACTICE_SCORE_SOURCE,
        WRONG_BOOK_BACKLOG_SOURCE,
        CONSECUTIVE_LOW_SCORE_SOURCE,
    }
)
LOAD_REDUCTION_CANDIDATE_SOURCES = frozenset({ROLLOVER_LOAD_REDUCTION_SOURCE})
REVIEW_TASK_PLAN_SOURCE_FALLBACK = "plan_policy_review_candidate"
SKIPPABLE_LOAD_REDUCTION_TASK_TYPES = frozenset({"lecture", "mock_exam", "practice"})
SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")


@dataclass(frozen=True)
class CandidateActionResult:
    candidate: dict[str, Any]
    plan_task_id: str | None = None
    target_date: str | None = None
    affected_task_ids: list[str] = field(default_factory=list)
    duplicate: bool = False
    plan_card_patch: dict | None = None


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(str(item).strip() for item in value if str(item).strip()))


def _normalize_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _target_date_from_payload(payload: dict[str, Any], *, now: datetime | None = None) -> date:
    explicit = payload.get("target_date")
    if isinstance(explicit, date):
        return explicit
    if isinstance(explicit, str) and explicit.strip():
        try:
            return date.fromisoformat(explicit.strip())
        except ValueError:
            pass
    policy = str(payload.get("target_date_policy") or "").strip()
    local_today = (now or now_utc()).astimezone(SHANGHAI_TZ).date()
    if policy == "today":
        return local_today
    return local_today + timedelta(days=1)


def _expires_at_for(target_date: date) -> datetime:
    local_end = datetime.combine(target_date + timedelta(days=7), time(23, 59, 59), tzinfo=SHANGHAI_TZ)
    return local_end.astimezone(UTC)


def _candidate_storage_payload(payload: dict[str, Any], *, target_date: date) -> dict[str, Any]:
    question_uids = _string_list(payload.get("question_uids") or payload.get("wrong_question_uids"))
    affected_task_ids = _string_list(payload.get("affected_task_ids") or payload.get("skip_task_ids"))
    affected_task_titles = _string_list(payload.get("affected_task_titles") or payload.get("skip_task_titles"))
    metrics = payload.get("metrics") if isinstance(payload.get("metrics"), dict) else {}
    return {
        **dict(payload),
        "target_date": target_date.isoformat(),
        "question_uids": question_uids,
        "wrong_question_uids": question_uids,
        "point_ids": _string_list(payload.get("point_ids")),
        "affected_task_ids": affected_task_ids,
        "skip_task_ids": affected_task_ids,
        "affected_task_titles": affected_task_titles,
        "metrics": metrics,
    }


def _mark_expired_if_needed(row: PlanAdjustmentCandidate, *, now: datetime | None = None) -> bool:
    current = now or now_utc()
    expires_at = _normalize_datetime(row.expires_at)
    if row.status == "pending" and expires_at is not None and expires_at <= current:
        row.status = "expired"
        return True
    return False


def _primary_action_label(kind: str) -> str:
    if kind == LOAD_REDUCTION_CANDIDATE_KIND:
        return "采纳减负"
    return "加入计划"


def serialize_plan_candidate(row: PlanAdjustmentCandidate) -> dict[str, Any]:
    payload = row.payload_json if isinstance(row.payload_json, dict) else {}
    target_date = row.target_date.isoformat() if row.target_date is not None else payload.get("target_date")
    question_uids = _string_list(payload.get("question_uids") or payload.get("wrong_question_uids"))
    affected_task_ids = _string_list(payload.get("affected_task_ids") or payload.get("skip_task_ids"))
    affected_task_titles = _string_list(payload.get("affected_task_titles"))
    estimated_delta = payload.get("estimated_minutes_delta")
    if estimated_delta is None and row.kind == LOAD_REDUCTION_CANDIDATE_KIND:
        estimated_delta = payload.get("estimated_minutes")
    return {
        "candidate_id": str(row.id),
        "kind": row.kind,
        "source": row.source,
        "source_ref_type": row.source_ref_type,
        "source_ref_id": row.source_ref_id,
        "status": row.status,
        "target_date": target_date,
        "title": str(payload.get("title") or ("为补做任务减负" if row.kind == LOAD_REDUCTION_CANDIDATE_KIND else "复习本次错题")),
        "section": str(payload.get("section") or "DS"),
        "question_uids": question_uids,
        "wrong_question_uids": question_uids,
        "point_ids": _string_list(payload.get("point_ids")),
        "estimated_minutes": int(payload.get("estimated_minutes") or 20),
        "estimated_minutes_delta": int(estimated_delta or 0),
        "affected_task_ids": affected_task_ids,
        "affected_task_titles": affected_task_titles,
        "metrics": payload.get("metrics") if isinstance(payload.get("metrics"), dict) else {},
        "next_suggestion": str(payload.get("next_suggestion") or ""),
        "primary_action_label": str(payload.get("primary_action_label") or _primary_action_label(row.kind)),
        "session_id": str(payload.get("session_id") or row.source_ref_id),
        "source_plan_task_id": payload.get("source_plan_task_id"),
        "accuracy": payload.get("accuracy"),
    }


def upsert_plan_adjustment_candidate(
    db: Session,
    *,
    user_id: int,
    kind: str,
    source: str,
    source_ref_type: str,
    source_ref_id: str,
    payload: dict[str, Any],
) -> PlanAdjustmentCandidate | None:
    normalized_kind = str(kind or "").strip()
    normalized_source = str(source or "").strip()
    normalized_ref_type = str(source_ref_type or "").strip()
    normalized_ref_id = str(source_ref_id or "").strip()
    if not normalized_kind or not normalized_source or not normalized_ref_type or not normalized_ref_id:
        return None

    current = now_utc()
    target_date = _target_date_from_payload(payload, now=current)
    storage_payload = _candidate_storage_payload(
        {**dict(payload), "source": normalized_source},
        target_date=target_date,
    )
    row = db.scalar(
        select(PlanAdjustmentCandidate)
        .where(
            and_(
                PlanAdjustmentCandidate.user_id == user_id,
                PlanAdjustmentCandidate.kind == normalized_kind,
                PlanAdjustmentCandidate.source == normalized_source,
                PlanAdjustmentCandidate.source_ref_type == normalized_ref_type,
                PlanAdjustmentCandidate.source_ref_id == normalized_ref_id,
            )
        )
        .with_for_update()
    )
    if row is not None:
        expired = _mark_expired_if_needed(row, now=current)
        if row.status == "pending" and not expired:
            row.target_date = target_date
            row.expires_at = _expires_at_for(target_date)
            row.payload_json = storage_payload
        db.flush()
        return row

    row = PlanAdjustmentCandidate(
        user_id=user_id,
        kind=normalized_kind,
        source=normalized_source,
        source_ref_type=normalized_ref_type,
        source_ref_id=normalized_ref_id,
        status="pending",
        target_date=target_date,
        expires_at=_expires_at_for(target_date),
        payload_json=storage_payload,
    )
    db.add(row)
    db.flush()
    return row


def _review_source_ref(payload: dict[str, Any], *, source: str) -> tuple[str, str]:
    if source == LOW_PRACTICE_SCORE_SOURCE:
        return REVIEW_TASK_CANDIDATE_REF_TYPE, str(payload.get("session_id") or "").strip()
    if source == WRONG_BOOK_BACKLOG_SOURCE:
        return "wrong_book_backlog", str(payload.get("source_ref_id") or payload.get("signal_date") or payload.get("target_date") or "").strip()
    if source == CONSECUTIVE_LOW_SCORE_SOURCE:
        return "practice_streak", str(
            payload.get("source_ref_id")
            or payload.get("streak_id")
            or payload.get("latest_session_id")
            or payload.get("session_id")
            or ""
        ).strip()
    return str(payload.get("source_ref_type") or REVIEW_TASK_CANDIDATE_REF_TYPE), str(
        payload.get("source_ref_id") or payload.get("session_id") or ""
    ).strip()


def upsert_review_task_candidate(
    db: Session,
    *,
    user_id: int,
    payload: dict[str, Any],
    source: str | None = None,
    source_ref_type: str | None = None,
    source_ref_id: str | None = None,
) -> PlanAdjustmentCandidate | None:
    question_uids = _string_list(payload.get("question_uids") or payload.get("wrong_question_uids"))
    if not question_uids:
        return None

    resolved_source = str(source or payload.get("source") or LOW_PRACTICE_SCORE_SOURCE).strip()
    if resolved_source not in REVIEW_TASK_CANDIDATE_SOURCES:
        resolved_source = LOW_PRACTICE_SCORE_SOURCE
    inferred_ref_type, inferred_ref_id = _review_source_ref(payload, source=resolved_source)
    return upsert_plan_adjustment_candidate(
        db,
        user_id=user_id,
        kind=REVIEW_TASK_CANDIDATE_KIND,
        source=resolved_source,
        source_ref_type=source_ref_type or inferred_ref_type,
        source_ref_id=source_ref_id or inferred_ref_id,
        payload={**dict(payload), "source": resolved_source},
    )


def upsert_load_reduction_candidate(
    db: Session,
    *,
    user_id: int,
    payload: dict[str, Any],
    source: str | None = None,
    source_ref_type: str | None = None,
    source_ref_id: str | None = None,
) -> PlanAdjustmentCandidate | None:
    affected_task_ids = _string_list(payload.get("affected_task_ids") or payload.get("skip_task_ids"))
    if not affected_task_ids:
        return None
    resolved_source = str(source or payload.get("source") or ROLLOVER_LOAD_REDUCTION_SOURCE).strip()
    if resolved_source not in LOAD_REDUCTION_CANDIDATE_SOURCES:
        resolved_source = ROLLOVER_LOAD_REDUCTION_SOURCE
    return upsert_plan_adjustment_candidate(
        db,
        user_id=user_id,
        kind=LOAD_REDUCTION_CANDIDATE_KIND,
        source=resolved_source,
        source_ref_type=source_ref_type or str(payload.get("source_ref_type") or "active_plan_rollover"),
        source_ref_id=source_ref_id or str(payload.get("source_ref_id") or "").strip(),
        payload={
            **dict(payload),
            "source": resolved_source,
            "target_date_policy": payload.get("target_date_policy") or "today",
        },
    )


def list_pending_plan_candidates(
    db: Session,
    *,
    user_id: int,
    target_date: date | None = None,
) -> list[dict[str, Any]]:
    clauses = [PlanAdjustmentCandidate.user_id == user_id, PlanAdjustmentCandidate.status == "pending"]
    if target_date is not None:
        clauses.append(PlanAdjustmentCandidate.target_date == target_date)
    rows = db.scalars(
        select(PlanAdjustmentCandidate)
        .where(and_(*clauses))
        .order_by(PlanAdjustmentCandidate.target_date.asc(), PlanAdjustmentCandidate.created_at.asc())
        .with_for_update()
    ).all()
    current = now_utc()
    pending: list[dict[str, Any]] = []
    for row in rows:
        if _mark_expired_if_needed(row, now=current):
            continue
        pending.append(serialize_plan_candidate(row))
    db.flush()
    return pending


def _coerce_candidate_id(candidate_id: Any):
    value = str(candidate_id or "").strip()
    if not value:
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_missing", "计划建议已失效")
    try:
        return UUID(value)
    except ValueError as exc:
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_invalid", "计划建议无效") from exc


def _load_candidate(db: Session, *, user_id: int, candidate_id: Any) -> PlanAdjustmentCandidate:
    row = db.scalar(
        select(PlanAdjustmentCandidate)
        .where(and_(PlanAdjustmentCandidate.id == _coerce_candidate_id(candidate_id), PlanAdjustmentCandidate.user_id == user_id))
        .with_for_update()
    )
    if row is None:
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_missing", "计划建议已失效")
    _mark_expired_if_needed(row)
    return row


def _assert_pending(row: PlanAdjustmentCandidate) -> None:
    if row.status == "pending":
        return
    if row.status == "expired":
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_expired", "计划建议已过期")
    if row.status == "dismissed":
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_dismissed", "计划建议已忽略")
    raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_adopted", "计划建议已加入计划")


def _active_plan_for_target(db: Session, *, user_id: int, target_date: date) -> StudyPlan:
    plan = db.scalar(
        select(StudyPlan)
        .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
        .order_by(StudyPlan.generated_at.desc())
        .with_for_update()
    )
    if plan is None:
        raise api_error(status.HTTP_409_CONFLICT, "active_plan_not_found", "当前没有 active StudyPlan")
    if target_date < plan.valid_from or target_date > plan.valid_to:
        raise api_error(status.HTTP_409_CONFLICT, "target_date_out_of_plan", "建议日期不在当前计划周期内")
    return plan


def _normalize_section(value: Any) -> str:
    normalized = str(value or "").strip().upper()
    section_map = {"NET": "CN"}
    normalized = section_map.get(normalized, normalized)
    return normalized if normalized in {"DS", "CO", "OS", "CN"} else "DS"


def _coerce_minutes(value: Any) -> int:
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        return 20
    return min(max(minutes, 5), 180)


def _coerce_accuracy(value: Any) -> float | None:
    try:
        accuracy = float(Decimal(str(value)))
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not 0 <= accuracy <= 1:
        return None
    return accuracy


def _plan_task_source_for_candidate(candidate: PlanAdjustmentCandidate) -> str:
    if len(candidate.source) <= 32:
        return candidate.source
    return REVIEW_TASK_PLAN_SOURCE_FALLBACK


def _existing_review_task(
    db: Session,
    *,
    plan: StudyPlan,
    user_id: int,
    candidate: PlanAdjustmentCandidate,
) -> PlanTask | None:
    payload = candidate.payload_json if isinstance(candidate.payload_json, dict) else {}
    session_id = str(payload.get("session_id") or "").strip()
    rows = db.scalars(
        select(PlanTask)
        .where(
            and_(
                PlanTask.plan_id == plan.id,
                PlanTask.user_id == user_id,
                PlanTask.task_type == "review",
            )
        )
        .order_by(PlanTask.created_at.asc(), PlanTask.id.asc())
        .with_for_update()
    ).all()
    for task in rows:
        ref_json = task.ref_json if isinstance(task.ref_json, dict) else {}
        if str(ref_json.get("candidate_id") or "") == str(candidate.id):
            return task
        if session_id and ref_json.get("source") == candidate.source and str(ref_json.get("session_id") or "") == session_id:
            return task
    return None


def _plan_card_patch(db: Session, *, user_id: int) -> dict | None:
    card = load_latest_plan_card(db, user_id=user_id)
    if card is None:
        return None
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    return {"payload": {"tasks": payload.get("tasks") or [], "rollover": payload.get("rollover")}}


def _review_adopted_result(
    db: Session,
    *,
    user_id: int,
    candidate: PlanAdjustmentCandidate,
    task: PlanTask,
    duplicate: bool,
) -> CandidateActionResult:
    return CandidateActionResult(
        candidate=serialize_plan_candidate(candidate),
        plan_task_id=str(task.id),
        target_date=task.date.isoformat(),
        duplicate=duplicate,
        plan_card_patch=_plan_card_patch(db, user_id=user_id),
    )


def _adopt_review_task_candidate(db: Session, *, user_id: int, candidate: PlanAdjustmentCandidate) -> CandidateActionResult:
    payload = candidate.payload_json if isinstance(candidate.payload_json, dict) else {}
    question_uids = _string_list(payload.get("question_uids") or payload.get("wrong_question_uids"))
    if not question_uids:
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_empty", "计划建议缺少错题")
    target_date = candidate.target_date
    if target_date is None:
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_invalid", "计划建议缺少目标日期")

    plan = _active_plan_for_target(db, user_id=user_id, target_date=target_date)
    existing = _existing_review_task(db, plan=plan, user_id=user_id, candidate=candidate)
    current = now_utc()
    if existing is not None:
        candidate.status = "adopted"
        candidate.adopted_plan_task_id = existing.id
        candidate.adopted_at = candidate.adopted_at or current
        db.flush()
        return _review_adopted_result(db, user_id=user_id, candidate=candidate, task=existing, duplicate=True)

    max_sort_order = int(
        db.scalar(select(func.coalesce(func.max(PlanTask.sort_order), 0)).where(PlanTask.plan_id == plan.id)) or 0
    )
    task = PlanTask(
        plan_id=plan.id,
        user_id=user_id,
        date=target_date,
        section=_normalize_section(payload.get("section")),
        task_type="review",
        task_source="ad_hoc",
        source=_plan_task_source_for_candidate(candidate),
        ref_json={
            "source": candidate.source,
            "candidate_id": str(candidate.id),
            "session_id": str(payload.get("session_id") or ""),
            "source_ref_type": candidate.source_ref_type,
            "source_ref_id": candidate.source_ref_id,
            "source_plan_task_id": payload.get("source_plan_task_id"),
            "wrong_question_uids": question_uids,
            "question_uids": question_uids,
            "point_ids": _string_list(payload.get("point_ids")),
            "accuracy": _coerce_accuracy(payload.get("accuracy")),
            "metrics": payload.get("metrics") if isinstance(payload.get("metrics"), dict) else {},
        },
        point_ids=_string_list(payload.get("point_ids")),
        estimated_minutes=_coerce_minutes(payload.get("estimated_minutes")),
        title=str(payload.get("title") or "").strip() or "复习本次错题",
        narrative=str(payload.get("narrative") or "复盘计划策略建议的错题。"),
        sort_order=max_sort_order + 1,
    )
    db.add(task)
    db.flush()
    candidate.status = "adopted"
    candidate.adopted_plan_task_id = task.id
    candidate.adopted_at = current
    db.flush()
    return _review_adopted_result(db, user_id=user_id, candidate=candidate, task=task, duplicate=False)


def _uuid_list(values: list[str]) -> list[UUID]:
    uuids: list[UUID] = []
    for value in values:
        try:
            uuids.append(UUID(str(value)))
        except ValueError as exc:
            raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_tasks_invalid", "计划建议包含无效任务") from exc
    return uuids


def _is_skippable_load_reduction_task(task: PlanTask, *, plan: StudyPlan, user_id: int) -> bool:
    if task.plan_id != plan.id or int(task.user_id) != int(user_id):
        return False
    if task.status != "pending" or task.completed_at is not None or task.manual_completed_at is not None or task.skipped_at is not None:
        return False
    if task.task_source != "auto":
        return False
    if task.task_type not in SKIPPABLE_LOAD_REDUCTION_TASK_TYPES:
        return False
    source = str(task.source or "")
    if source.startswith("plan_policy_"):
        return False
    ref_json = task.ref_json if isinstance(task.ref_json, dict) else {}
    if str(ref_json.get("source") or "").startswith("plan_policy_"):
        return False
    return True


def _adopt_load_reduction_candidate(db: Session, *, user_id: int, candidate: PlanAdjustmentCandidate) -> CandidateActionResult:
    payload = candidate.payload_json if isinstance(candidate.payload_json, dict) else {}
    target_date = candidate.target_date
    if target_date is None:
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_invalid", "计划建议缺少目标日期")
    affected_task_ids = _string_list(payload.get("affected_task_ids") or payload.get("skip_task_ids"))
    if not affected_task_ids:
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_empty", "计划建议缺少减负任务")

    plan = _active_plan_for_target(db, user_id=user_id, target_date=target_date)
    task_uuid_list = _uuid_list(affected_task_ids)
    tasks = db.scalars(select(PlanTask).where(PlanTask.id.in_(task_uuid_list)).with_for_update()).all()
    tasks_by_id = {str(task.id): task for task in tasks}
    if len(tasks_by_id) != len(affected_task_ids):
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_tasks_unavailable", "建议减负的任务已不可跳过")

    ordered_tasks = [tasks_by_id[task_id] for task_id in affected_task_ids]
    if not all(_is_skippable_load_reduction_task(task, plan=plan, user_id=user_id) for task in ordered_tasks):
        raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_tasks_unavailable", "建议减负的任务已不可跳过")

    current = now_utc()
    for task in ordered_tasks:
        task.status = "skipped"
        task.skipped_at = current
    candidate.status = "adopted"
    candidate.adopted_at = current
    db.flush()
    return CandidateActionResult(
        candidate=serialize_plan_candidate(candidate),
        target_date=target_date.isoformat(),
        affected_task_ids=affected_task_ids,
        duplicate=False,
        plan_card_patch=_plan_card_patch(db, user_id=user_id),
    )


def adopt_plan_candidate(db: Session, *, user_id: int, candidate_id: Any) -> CandidateActionResult:
    candidate = _load_candidate(db, user_id=user_id, candidate_id=candidate_id)
    if candidate.status == "adopted":
        if candidate.kind == REVIEW_TASK_CANDIDATE_KIND and candidate.adopted_plan_task_id is not None:
            task = db.scalar(select(PlanTask).where(PlanTask.id == candidate.adopted_plan_task_id).with_for_update())
            if task is not None:
                return _review_adopted_result(db, user_id=user_id, candidate=candidate, task=task, duplicate=True)
        if candidate.kind == LOAD_REDUCTION_CANDIDATE_KIND:
            serialized = serialize_plan_candidate(candidate)
            return CandidateActionResult(
                candidate=serialized,
                target_date=serialized.get("target_date"),
                affected_task_ids=_string_list(serialized.get("affected_task_ids")),
                duplicate=True,
                plan_card_patch=_plan_card_patch(db, user_id=user_id),
            )
    _assert_pending(candidate)

    if candidate.kind == REVIEW_TASK_CANDIDATE_KIND:
        return _adopt_review_task_candidate(db, user_id=user_id, candidate=candidate)
    if candidate.kind == LOAD_REDUCTION_CANDIDATE_KIND:
        return _adopt_load_reduction_candidate(db, user_id=user_id, candidate=candidate)
    raise api_error(status.HTTP_409_CONFLICT, "plan_candidate_invalid", "计划建议类型暂不支持")


def dismiss_plan_candidate(db: Session, *, user_id: int, candidate_id: Any) -> CandidateActionResult:
    candidate = _load_candidate(db, user_id=user_id, candidate_id=candidate_id)
    _assert_pending(candidate)
    candidate.status = "dismissed"
    candidate.dismissed_at = now_utc()
    db.flush()
    return CandidateActionResult(candidate=serialize_plan_candidate(candidate))
