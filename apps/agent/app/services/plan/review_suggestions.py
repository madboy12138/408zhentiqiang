from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.core.time import now_utc
from app.models import PlanTask, StudyPlan
from app.services.plan.orchestrator import load_latest_plan_card
from app.services.plan.policy import REVIEW_TASK_CANDIDATE_SOURCE


SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(str(item).strip() for item in value if str(item).strip()))


def _candidate_payload(card: dict) -> dict:
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    candidate = payload.get("review_task_candidate") if isinstance(payload.get("review_task_candidate"), dict) else None
    if candidate is None:
        raise api_error(status.HTTP_409_CONFLICT, "review_candidate_missing", "复习建议已失效")
    return dict(candidate)


def _target_date() -> date:
    return now_utc().astimezone(SHANGHAI_TZ).date() + timedelta(days=1)


def _active_plan_for_target(db: Session, *, user_id: int, target_date) -> StudyPlan:
    plan = db.scalar(
        select(StudyPlan)
        .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
        .order_by(StudyPlan.generated_at.desc())
        .with_for_update()
    )
    if plan is None:
        raise api_error(status.HTTP_409_CONFLICT, "active_plan_not_found", "当前没有 active StudyPlan")
    if target_date < plan.valid_from or target_date > plan.valid_to:
        raise api_error(status.HTTP_409_CONFLICT, "target_date_out_of_plan", "明日不在当前计划周期内")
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


def _existing_review_task(db: Session, *, plan: StudyPlan, user_id: int, session_id: str) -> PlanTask | None:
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
        if str(ref_json.get("session_id") or "") == session_id:
            return task
    return None


def _plan_card_patch(db: Session, *, user_id: int) -> dict | None:
    card = load_latest_plan_card(db, user_id=user_id)
    if card is None:
        return None
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    return {"payload": {"tasks": payload.get("tasks") or [], "rollover": payload.get("rollover")}}


def _summary_card_patch(*, task: PlanTask, duplicate: bool) -> dict:
    return {
        "payload": {
            "review_task_candidate": None,
            "review_suggestion_adopted": {
                "plan_task_id": str(task.id),
                "date": task.date.isoformat(),
                "duplicate": duplicate,
            },
            "next_suggestion": "已加入明日复习，回到计划首页即可开始。",
        },
        "actions": [{"action_id": "back_to_home", "label": "返回首页", "kind": "primary", "handler": "client"}],
    }


def adopt_review_suggestion(db: Session, *, user_id: int, card: dict) -> dict:
    candidate = _candidate_payload(card)
    question_uids = _string_list(candidate.get("question_uids") or candidate.get("wrong_question_uids"))
    if not question_uids:
        raise api_error(status.HTTP_409_CONFLICT, "review_candidate_empty", "复习建议缺少错题")

    target_date = _target_date()
    plan = _active_plan_for_target(db, user_id=user_id, target_date=target_date)
    session_id = str(candidate.get("session_id") or "").strip()
    if not session_id:
        raise api_error(status.HTTP_409_CONFLICT, "review_candidate_invalid", "复习建议缺少练习会话")

    existing = _existing_review_task(db, plan=plan, user_id=user_id, session_id=session_id)
    duplicate = existing is not None
    if existing is not None:
        db.flush()
        return {
            "plan_task_id": str(existing.id),
            "target_date": existing.date.isoformat(),
            "duplicate": True,
            "card_patch": _summary_card_patch(task=existing, duplicate=True),
            "plan_card_patch": _plan_card_patch(db, user_id=user_id),
        }

    max_sort_order = int(
        db.scalar(select(func.coalesce(func.max(PlanTask.sort_order), 0)).where(PlanTask.plan_id == plan.id)) or 0
    )
    task = PlanTask(
        plan_id=plan.id,
        user_id=user_id,
        date=target_date,
        section=_normalize_section(candidate.get("section")),
        task_type="review",
        task_source="ad_hoc",
        source=REVIEW_TASK_CANDIDATE_SOURCE,
        ref_json={
            "source": REVIEW_TASK_CANDIDATE_SOURCE,
            "session_id": session_id,
            "source_plan_task_id": candidate.get("source_plan_task_id"),
            "wrong_question_uids": question_uids,
            "point_ids": _string_list(candidate.get("point_ids")),
            "accuracy": _coerce_accuracy(candidate.get("accuracy")),
        },
        point_ids=_string_list(candidate.get("point_ids")),
        estimated_minutes=_coerce_minutes(candidate.get("estimated_minutes")),
        title=str(candidate.get("title") or "").strip() or "复习本次错题",
        narrative="复盘低分练习暴露的错题。",
        sort_order=max_sort_order + 1,
    )
    db.add(task)
    db.flush()
    return {
        "plan_task_id": str(task.id),
        "target_date": task.date.isoformat(),
        "duplicate": duplicate,
        "card_patch": _summary_card_patch(task=task, duplicate=False),
        "plan_card_patch": _plan_card_patch(db, user_id=user_id),
    }
