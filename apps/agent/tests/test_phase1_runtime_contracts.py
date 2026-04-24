from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.cards.contracts import DeferredEventFields, RuntimeCardPart, SessionStatePayload
from app.orchestrator.checkpointer import build_checkpoint_conn_string


def test_runtime_card_part_accepts_whitelisted_action() -> None:
    card = RuntimeCardPart.model_validate(
        {
            "type": "card",
            "card_id": str(uuid4()),
            "card_type": "plan_card",
            "card_version": "1.0",
            "state": "active",
            "payload": {"plan_id": str(uuid4())},
            "actions": [{"action_id": "adopt", "label": "采纳", "kind": "primary", "handler": "server"}],
            "origin": {"type": None, "refs": [], "label": "用户直接请求"},
        }
    )

    assert card.card_type == "plan_card"


def test_runtime_card_part_rejects_unknown_action() -> None:
    with pytest.raises(ValidationError):
        RuntimeCardPart.model_validate(
            {
                "type": "card",
                "card_id": str(uuid4()),
                "card_type": "wrong_book_card",
                "card_version": "1.0",
                "state": "active",
                "payload": {},
                "actions": [{"action_id": "invent_action", "label": "未知", "handler": "server"}],
            }
        )


def test_checkpoint_conn_string_sets_langgraph_schema_search_path() -> None:
    conn_string = build_checkpoint_conn_string(
        "postgresql+psycopg://user:pass@localhost:5432/app_db?sslmode=disable",
        schema="langgraph_checkpoints",
    )

    assert conn_string.startswith("postgresql://user:pass@localhost:5432/app_db?")
    assert "sslmode=disable" in conn_string
    assert "options=-c%20" in conn_string
    assert "search_path%3Dlanggraph_checkpoints%2Cpublic" in conn_string


def test_phase1_payload_models_match_new_nullable_fields() -> None:
    session_state = SessionStatePayload.model_validate({"user_id": 42, "state_key": "immersion_lock"})
    deferred_fields = DeferredEventFields.model_validate({})

    assert session_state.thread_id is None
    assert session_state.state_payload == {}
    assert deferred_fields.payload_schema_version is None
    assert deferred_fields.deferred_reason is None


def test_card_action_whitelist_covers_every_card_type() -> None:
    from typing import get_args

    from app.cards.contracts import CARD_ACTION_WHITELIST, CardType

    literal_values = set(get_args(CardType))
    assert literal_values == set(CARD_ACTION_WHITELIST), (
        "CARD_ACTION_WHITELIST must stay in sync with CardType Literal"
    )


def test_deprecated_card_types_are_documented() -> None:
    from app.cards.contracts import DEPRECATED_CARD_TYPES

    assert DEPRECATED_CARD_TYPES == frozenset(
        {"home_ask_agent_card", "onboarding_welcome", "greeting"}
    )
