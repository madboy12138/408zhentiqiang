from __future__ import annotations

from typing import Any, Literal, TypedDict


RouteKind = Literal["chat", "generate_card", "update_existing_card", "push_chat_message", "defer", "noop"]


class AgentState(TypedDict, total=False):
    user_id: int
    thread_id: str
    source: str
    event_type: str
    source_card_id: str
    input_text: str
    event: dict[str, Any]
    conversation_history: list[dict[str, Any]]
    coach_persona: str
    user_context: dict[str, Any]
    immersion_lock: dict[str, Any] | None
    deferred: bool
    deferred_reason: str
    deferred_event: dict[str, Any]
    deferred_queue_depth: int
    route: dict[str, Any] | str
    route_kind: RouteKind
    target_card_type: str
    target_card_state: str
    generator_input: dict[str, Any]
    conversation_tool: str
    current_card: dict[str, Any]
    card_id: str
    card: dict[str, Any]
    cards: list[dict[str, Any]]
    card_patch: dict[str, Any]
    chat_message: str
    persisted_events: list[dict[str, Any]]
    message_id: str
    placeholder_message_id: str
    error: dict[str, Any] | str
    metadata: dict[str, Any]
