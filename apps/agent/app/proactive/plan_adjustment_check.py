from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha1
from typing import Any

from sqlalchemy.orm import Session

from app.models import Thread
from app.proactive.engine import CooldownStore, RedisCooldownStore
from app.services.plan.candidates import (
    build_plan_adjustment_governance_summary,
    list_pending_plan_candidates,
)
from app.services.thread_events import StreamEvent, emit_assistant_message


PLAN_ADJUSTMENT_PROACTIVE_COOLDOWN_SECONDS = 24 * 60 * 60
PLAN_ADJUSTMENT_PROACTIVE_TRIGGER_PREFIX = "plan_adjustment_candidates"


@dataclass(frozen=True)
class PlanAdjustmentProactiveReminder:
    governance_summary: dict[str, Any]
    message_text: str
    trigger_type: str


def _first_text(*values: Any) -> str:
    for value in values:
        text = str(value or "").strip()
        if text:
            return text
    return ""


def _governance_hash(governance_summary: dict[str, Any]) -> str:
    raw = json.dumps(governance_summary, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return sha1(raw.encode("utf-8")).hexdigest()[:16]


def _proactive_message(governance_summary: dict[str, Any]) -> str:
    visible_count = int(governance_summary.get("visible_count") or 0)
    if visible_count <= 0:
        return ""

    top_candidate = governance_summary.get("top_candidate")
    top_candidate = top_candidate if isinstance(top_candidate, dict) else {}
    explanation = str(top_candidate.get("explanation") or "").strip()

    review_focus = governance_summary.get("review_focus")
    if isinstance(review_focus, dict):
        focus_name = _first_text(review_focus.get("point_name"), review_focus.get("title"))
        if focus_name:
            explanation_part = explanation if explanation else ""
            return f"你有 {visible_count} 条建议待确认，主要是关于 {focus_name} 的复习。{explanation_part}要不要现在看看？"

    load_reduction = governance_summary.get("load_reduction")
    if isinstance(load_reduction, dict):
        load_title = _first_text(load_reduction.get("title"))
        if load_title:
            explanation_part = explanation if explanation else ""
            return f"你有 {visible_count} 条建议待确认，主要是关于 {load_title} 的减负。{explanation_part}要不要现在看看？"

    return ""


def check_plan_adjustment_proactive_reminder(
    db: Session,
    *,
    user_id: int,
    cooldown_store: CooldownStore | None = None,
) -> PlanAdjustmentProactiveReminder | None:
    candidates = list_pending_plan_candidates(db, user_id=user_id)
    governance_summary = build_plan_adjustment_governance_summary(db, user_id=user_id, candidates=candidates)
    message_text = _proactive_message(governance_summary)
    if not message_text:
        return None

    trigger_type = f"{PLAN_ADJUSTMENT_PROACTIVE_TRIGGER_PREFIX}:{_governance_hash(governance_summary)}"
    store = cooldown_store or RedisCooldownStore()
    if not store.claim(
        user_id=user_id,
        trigger_type=trigger_type,
        ttl_seconds=PLAN_ADJUSTMENT_PROACTIVE_COOLDOWN_SECONDS,
    ):
        return None

    return PlanAdjustmentProactiveReminder(
        governance_summary=governance_summary,
        message_text=message_text,
        trigger_type=trigger_type,
    )


def maybe_emit_plan_adjustment_proactive_reminder(
    db: Session,
    *,
    user_id: int,
    thread: Thread,
    cooldown_store: CooldownStore | None = None,
) -> list[StreamEvent]:
    reminder = check_plan_adjustment_proactive_reminder(
        db,
        user_id=user_id,
        cooldown_store=cooldown_store,
    )
    if reminder is None:
        return []
    return emit_assistant_message(
        db,
        thread=thread,
        content=[{"type": "text", "text": reminder.message_text}],
        meta={
            "source": "proactive",
            "trigger_type": reminder.trigger_type,
        },
    )
