from __future__ import annotations

from fastapi import status
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.services.plan.candidates import adopt_plan_candidate


def _candidate_id(card: dict) -> str:
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    candidate = payload.get("review_task_candidate") if isinstance(payload.get("review_task_candidate"), dict) else None
    value = str((candidate or {}).get("candidate_id") or "").strip()
    if not value:
        raise api_error(status.HTTP_409_CONFLICT, "review_candidate_missing", "复习建议已失效")
    return value


def _summary_card_patch(*, plan_task_id: str, target_date: str | None, duplicate: bool) -> dict:
    return {
        "payload": {
            "review_task_candidate": None,
            "review_suggestion_adopted": {
                "plan_task_id": plan_task_id,
                "date": target_date,
                "duplicate": duplicate,
            },
            "next_suggestion": "已加入计划，回到计划首页即可开始。",
        },
        "actions": [{"action_id": "back_to_home", "label": "返回首页", "kind": "primary", "handler": "client"}],
    }


def adopt_review_suggestion(db: Session, *, user_id: int, card: dict) -> dict:
    result = adopt_plan_candidate(db, user_id=user_id, candidate_id=_candidate_id(card))
    if not result.plan_task_id:
        raise api_error(status.HTTP_409_CONFLICT, "review_candidate_invalid", "复习建议无法加入计划")
    return {
        "plan_task_id": result.plan_task_id,
        "target_date": result.target_date,
        "duplicate": result.duplicate,
        "card_patch": _summary_card_patch(
            plan_task_id=result.plan_task_id,
            target_date=result.target_date,
            duplicate=result.duplicate,
        ),
        "plan_card_patch": result.plan_card_patch,
    }
