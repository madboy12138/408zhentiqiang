from __future__ import annotations

import uuid

import pytest

from app.core.config import settings
from app.orchestrator.graph import build_agent_graph


@pytest.fixture()
def redis_session_state(monkeypatch):
    pytest.importorskip("redis")
    from app.orchestrator import deferred_queue
    from app.orchestrator.nodes import immersion as immersion_node
    from app.state.redis_client import SessionState, SessionStateError

    namespace = f"kaoyan-agent-tests:{uuid.uuid4()}"
    state = SessionState.from_url(
        settings.redis_url,
        namespace=namespace,
        immersion_lock_ttl_seconds=30,
    )
    try:
        state.ping()
    except SessionStateError as exc:
        pytest.skip(f"Redis is not available: {exc}")

    monkeypatch.setattr(immersion_node, "get_session_state", lambda: state)
    monkeypatch.setattr(deferred_queue, "get_session_state", lambda: state)
    yield state
    for key in state.redis.scan_iter(f"{namespace}:*"):
        state.redis.delete(key)


def test_immersion_check_allows_normal_state_to_reach_router(redis_session_state):
    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "event_type": "proactive",
            "route": "noop",
        }
    )

    assert result["deferred"] is False
    assert result["immersion_lock"] is None
    assert result["route_kind"] == "noop"
    assert "deferred_queue_depth" not in result


def test_immersion_check_blocks_proactive_event_before_router(redis_session_state):
    from app.state.redis_client import ImmersionLock

    redis_session_state.set_immersion_lock(
        ImmersionLock(
            user_id=42,
            card_id="question-card-1",
            thread_id="thread-1",
            source="practice",
        )
    )

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "event_type": "proactive",
            "target_card_type": "concept_explanation_card",
            "event": {"event_type": "proactive", "reason": "weak_point"},
        }
    )

    assert result["deferred"] is True
    assert result["deferred_queue_depth"] == 1
    assert result["deferred_reason"] == "immersion_lock:proactive"
    assert result["immersion_lock"]["card_id"] == "question-card-1"
    assert "route_kind" not in result
    assert redis_session_state.redis.llen(redis_session_state.namespace + ":deferred:42") == 1


def test_immersion_check_allows_event_from_current_immersion_card(redis_session_state):
    from app.state.redis_client import ImmersionLock

    redis_session_state.set_immersion_lock(
        ImmersionLock(
            user_id=42,
            card_id="question-card-1",
            thread_id="thread-1",
            source="practice",
        )
    )

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "event_type": "card_action",
            "source_card_id": "question-card-1",
            "route": "noop",
            "event": {
                "event_type": "card_action",
                "source_card_id": "question-card-1",
                "action_id": "submit",
            },
        }
    )

    assert result["deferred"] is False
    assert result["immersion_lock"]["card_id"] == "question-card-1"
    assert result["route_kind"] == "noop"
    assert "deferred_queue_depth" not in result
