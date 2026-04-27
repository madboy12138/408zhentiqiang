from __future__ import annotations

from dataclasses import dataclass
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
REVIEW_TASK_CANDIDATE_SOURCE = "plan_policy_low_practice_score"
REVIEW_TASK_CANDIDATE_REF_TYPE = "practice_session"
SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")


@dataclass(frozen=True)
class CandidateActionResult:
    candidate: dict[str, Any]
    plan_task_id: str | None = None
    target_date: str | None = None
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
    if policy == "tomorrow":
        return (now or now_utc()).astimezone(SHANGHAI_TZ).date() + timedelta(days=1)
    return (now or now_utc()).astimezone(SHANGHAI_TZ).date() + timedelta(days=1)


def _expires_at_for(target_date: date) -> datetime:
    local_end = datetime.combine(target_date + timedelta(days=7), time(23, 59, 59), tzinfo=SHANGHAI_TZ)
    return local_end.astimezone(UTC)


def _candidate_storage_payload(payload: dict[str, Any], *, target_date: date) -> dict[str, Any]:
    question_uids = _string_list(payload.get("question_uids") or payload.get("wrong_question_uids"))
    return {
        **dict(payload),
        "target_date": target_date.isoformat(),
        "question_uids": question_uids,
        "wrong_question_uids": question_uids,
        "point_ids": _string_list(payload.get("point_ids")),
    }


def _mark_expired_if_needed(row: PlanAdjustmentCandidate, *, now: datetime | None = None) -> bool:
    current = now or now_utc()
    expires_at = _normalize_datetime(row.expires_at)
    if row.status == "pending" and expires_at is not None and expires_at <= current:
        row.status = "expired"
        return True
    return False


def serialize_plan_candidate(row: PlanAdjustmentCandidate) -> dict[str, Any]:
    payload = row.payload_json if isinstance(row.payload_json, dict) else {}
    target_date = row.target_date.isoformat() if row.target_date is not None else payload.get("target_date")
    question_uids = _string_list(payload.get("question_uids") or payload.get("wrong_question_uids"))
    return {
        "candidate_id": str(row.id),
        "kind": row.kind,
        "source": row.source,
        "source_ref_type": row.source_ref_type,
        "source_ref_id": row.source_ref_id,
        "status": row.status,
        "target_date": target_date,
        "title": str(payload.get("title") or "复习本次错题"),
        "section": str(payload.get("section") or "DS"),
        "question_uids": question_uids,
        "wrong_question_uids": question_uids,
        "point_ids": _string_list(payload.get("point_ids")),
        "estimated_minutes": int(payload.get("estimated_minutes") or 20),
        "next_suggestion": str(payload.get("next_suggestion") or ""),
        "session_id": str(payload.get("session_id") or row.source_ref_id),
        "source_plan_task_id": payload.get("source_plan_task_id"),
        "accuracy": payload.get("accuracy"),
    }


def upsert_review_task_candidate(
    db: Session,
    *,
    user_id: int,
    payload: dict[str, Any],
) -> PlanAdjustmentCandidate | None:
    session_id = str(payload.get("session_id") or "").strip()
    question_uids = _string_list(payload.get("question_uids") or payload.get("wrong_question_uids"))
    if not session_id or not question_uids:
        return None

    current = now_utc()
    target_date = _target_date_from_payload(payload, now=current)
    row = db.scalar(
        select(PlanAdjustmentCandidate)
        .where(
            and_(
                PlanAdjustmentCandidate.user_id == user_id,
                PlanAdjustmentCandidate.kind == REVIEW_TASK_CANDIDATE_KIND,
                PlanAdjustmentCandidate.source == REVIEW_TASK_CANDIDATE_SOURCE,
                PlanAdjustmentCandidate.source_ref_type == REVIEW_TASK_CANDIDATE_REF_TYPE,
                PlanAdjustmentCandidate.source_ref_id == session_id,
            )
        )
        .with_for_update()
    )
    if row is not None:
        expired = _mark_expired_if_needed(row, now=current)
        if row.status == "pending" and not expired:
            row.target_date = target_date
            row.expires_at = _expires_at_for(target_date)
            row.payload_json = _candidate_storage_payload(payload, target_date=target_date)
        db.flush()
        return row

    row = PlanAdjustmentCandidate(
        user_id=user_id,
        kind=REVIEW_TASK_CANDIDATE_KIND,
        source=REVIEW_TASK_CANDIDATE_SOURCE,
        source_ref_type=REVIEW_TASK_CANDIDATE_REF_TYPE,
        source_ref_id=session_id,
        status="pending",
        target_date=target_date,
        expires_at=_expires_at_for(target_date),
        payload_json=_candidate_storage_payload(payload, target_date=target_date),
    )
    db.add(row)
    db.flush()
    return row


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


def _existing_review_task(
    db: Session,
    *,
    plan: StudyPlan,
    user_id: int,
    candidate: PlanAdjustmentCandidate,
) -> PlanTask | None:
    payload = candidate.payload_json if isinstance(candidate.payload_json, dict) else {}
    session_id = str(payload.get("session_id") or candidate.source_ref_id or "").strip()
    rows = db.scalars(
        select(PlanTask)
        .where(
            and_(
                PlanTask.plan_id == plan.id,
                PlanTask.user_id == user_id,
                PlanTask.task_type == "review",
                PlanTask.source == REVIEW_TASK_CANDIDATE_SOURCE,
            )
        )
        .order_by(PlanTask.created_at.asc(), PlanTask.id.asc())
        .with_for_update()
    ).all()
    for task in rows:
        ref_json = task.ref_json if isinstance(task.ref_json, dict) else {}
        if str(ref_json.get("candidate_id") or "") == str(candidate.id):
            return task
        if session_id and str(ref_json.get("session_id") or "") == session_id:
            return task
    return None


def _plan_card_patch(db: Session, *, user_id: int) -> dict | None:
    card = load_latest_plan_card(db, user_id=user_id)
    if card is None:
        return None
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    return {"payload": {"tasks": payload.get("tasks") or [], "rollover": payload.get("rollover")}}


def _adopted_result(
    db: Session,
    *,
    user_id: int,
    candidate: PlanAdjustmentCandidate,
    task: PlanTask,
    duplicate: bool,
) -> CandidateActionResult:
    serialized = serialize_plan_candidate(candidate)
    return CandidateActionResult(
        candidate=serialized,
        plan_task_id=str(task.id),
        target_date=task.date.isoformat(),
        duplicate=duplicate,
        plan_card_patch=_plan_card_patch(db, user_id=user_id),
    )


def adopt_plan_candidate(db: Session, *, user_id: int, candidate_id: Any) -> CandidateActionResult:
    candidate = _load_candidate(db, user_id=user_id, candidate_id=candidate_id)
    if candidate.status == "adopted" and candidate.adopted_plan_task_id is not None:
        task = db.scalar(select(PlanTask).where(PlanTask.id == candidate.adopted_plan_task_id).with_for_update())
        if task is not None:
            return _adopted_result(db, user_id=user_id, candidate=candidate, task=task, duplicate=True)
    _assert_pending(candidate)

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
        return _adopted_result(db, user_id=user_id, candidate=candidate, task=existing, duplicate=True)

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
        source=REVIEW_TASK_CANDIDATE_SOURCE,
        ref_json={
            "source": REVIEW_TASK_CANDIDATE_SOURCE,
            "candidate_id": str(candidate.id),
            "session_id": str(payload.get("session_id") or candidate.source_ref_id),
            "source_plan_task_id": payload.get("source_plan_task_id"),
            "wrong_question_uids": question_uids,
            "point_ids": _string_list(payload.get("point_ids")),
            "accuracy": _coerce_accuracy(payload.get("accuracy")),
        },
        point_ids=_string_list(payload.get("point_ids")),
        estimated_minutes=_coerce_minutes(payload.get("estimated_minutes")),
        title=str(payload.get("title") or "").strip() or "复习本次错题",
        narrative="复盘低分练习暴露的错题。",
        sort_order=max_sort_order + 1,
    )
    db.add(task)
    db.flush()
    candidate.status = "adopted"
    candidate.adopted_plan_task_id = task.id
    candidate.adopted_at = current
    db.flush()
    return _adopted_result(db, user_id=user_id, candidate=candidate, task=task, duplicate=False)


def dismiss_plan_candidate(db: Session, *, user_id: int, candidate_id: Any) -> CandidateActionResult:
    candidate = _load_candidate(db, user_id=user_id, candidate_id=candidate_id)
    _assert_pending(candidate)
    candidate.status = "dismissed"
    candidate.dismissed_at = now_utc()
    db.flush()
    return CandidateActionResult(candidate=serialize_plan_candidate(candidate))
