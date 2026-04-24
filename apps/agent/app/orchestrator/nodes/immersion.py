from __future__ import annotations

from typing import Any

from app.orchestrator.state import AgentState
from app.state.redis_client import ImmersionLock, get_session_state


def _event_value(state: AgentState, key: str) -> Any:
    value = state.get(key)
    if value is not None:
        return value
    event = state.get("event")
    if isinstance(event, dict):
        return event.get(key)
    return None


def _source_card_id(state: AgentState) -> str | None:
    value = _event_value(state, "source_card_id") or _event_value(state, "card_id")
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _event_type(state: AgentState) -> str:
    value = _event_value(state, "event_type") or "unknown"
    return str(value or "unknown")


def _is_from_immersion_card(state: AgentState, lock: ImmersionLock) -> bool:
    return _source_card_id(state) == str(lock.card_id)


def immersion_check_node(state: AgentState) -> dict[str, Any]:
    user_id = int(state.get("user_id") or 0)
    if user_id <= 0:
        raise ValueError("user_id is required for immersion_check")

    lock = get_session_state().get_immersion_lock(user_id)
    if lock is None:
        return {"immersion_lock": None, "deferred": False}

    lock_payload = lock.model_dump(mode="json", exclude_none=True)
    if _is_from_immersion_card(state, lock):
        return {"immersion_lock": lock_payload, "deferred": False}

    event_type = _event_type(state)
    return {
        "immersion_lock": lock_payload,
        "deferred": True,
        "deferred_reason": f"immersion_lock:{event_type}",
        "deferred_event": state.get("event") or {},
    }


def defer_stub_node(state: AgentState) -> dict[str, Any]:
    return {
        "defer_stubbed": True,
        "deferred": True,
        "persisted_events": [],
    }
