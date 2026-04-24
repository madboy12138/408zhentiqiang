from __future__ import annotations

from typing import Any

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


def _deferred_payload(state: AgentState) -> dict[str, Any]:
    payload = {key: value for key, value in state.items() if key not in _TRANSIENT_KEYS}
    payload["user_id"] = int(state.get("user_id") or 0)
    return payload


def defer_node(state: AgentState) -> dict[str, Any]:
    user_id = int(state.get("user_id") or 0)
    if user_id <= 0:
        raise ValueError("user_id is required for defer_node")
    reason = str(state.get("deferred_reason") or "immersion_lock")
    depth = enqueue_deferred_event(user_id, _deferred_payload(state), reason=reason)
    return {
        "deferred": True,
        "deferred_queue_depth": depth,
        "persisted_events": [],
    }
