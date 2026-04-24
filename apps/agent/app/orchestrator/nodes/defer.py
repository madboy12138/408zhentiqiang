from __future__ import annotations

from typing import Any

from app.core.time import now_utc
from app.orchestrator.deferred_queue import enqueue_deferred_event
from app.orchestrator.state import AgentState


_TRANSIENT_KEYS = {
    "immersion_lock",
    "deferred",
    "deferred_reason",
    "deferred_event",
    "deferred_queue_depth",
    "defer_stubbed",
    "route",
    "route_kind",
    "conversation_tool",
    "persisted_events",
    "message_id",
    "error",
}

_USER_ACTION_SOURCES = {"user", "user_action", "card_action", "client"}


def _deferred_payload(state: AgentState) -> dict[str, Any]:
    payload = {key: value for key, value in state.items() if key not in _TRANSIENT_KEYS}
    payload["user_id"] = int(state.get("user_id") or 0)
    return payload


def _event_name(state: AgentState) -> str:
    source = str(state.get("source") or "").strip().lower()
    if source in _USER_ACTION_SOURCES:
        return "card.queued"
    return "card.deferred"


def _notification_payload(state: AgentState, *, depth: int, reason: str) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "user_id": int(state.get("user_id") or 0),
        "reason": reason,
        "queue_depth": int(depth),
        "deferred_at": now_utc().isoformat(),
    }
    for key in ("thread_id", "source_card_id", "target_card_type", "target_card_state", "event_type", "source"):
        value = state.get(key)
        if value:
            payload[key] = value
    lock = state.get("immersion_lock")
    if isinstance(lock, dict):
        lock_card_id = lock.get("card_id")
        if lock_card_id:
            payload["blocking_card_id"] = lock_card_id
    return payload


def defer_node(state: AgentState) -> dict[str, Any]:
    user_id = int(state.get("user_id") or 0)
    if user_id <= 0:
        raise ValueError("user_id is required for defer_node")
    reason = str(state.get("deferred_reason") or "immersion_lock")
    depth = enqueue_deferred_event(user_id, _deferred_payload(state), reason=reason)
    notification = {
        "seq": None,
        "event_name": _event_name(state),
        "payload": _notification_payload(state, depth=depth, reason=reason),
    }
    return {
        "deferred": True,
        "deferred_queue_depth": depth,
        "persisted_events": [notification],
    }
