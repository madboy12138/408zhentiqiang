from __future__ import annotations

import uuid
from importlib import import_module

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models import Message, Thread, UserProfile
from app.orchestrator import deferred_queue
from app.orchestrator.graph import build_agent_graph
from app.orchestrator.nodes import conversation as conversation_module
from app.services import deepseek


class _NoImmersionState:
    def get_immersion_lock(self, _user_id: int):
        return None


def _patch_sessions(monkeypatch, SessionLocal) -> None:
    persist_module = import_module("app.orchestrator.nodes.persist")
    immersion_module = import_module("app.orchestrator.nodes.immersion")
    monkeypatch.setattr(persist_module, "SessionLocal", SessionLocal)
    monkeypatch.setattr(conversation_module, "SessionLocal", SessionLocal)
    monkeypatch.setattr(immersion_module, "get_session_state", lambda: _NoImmersionState())


def _create_home_thread(SessionLocal, *, coach_persona: str = "balanced") -> str:
    with SessionLocal() as db:
        profile = UserProfile(user_id=42, coach_persona=coach_persona, onboarding_status="completed")
        thread = Thread(user_id=42, kind="home")
        db.add_all([profile, thread])
        db.commit()
        return str(thread.id)


def _text_messages(SessionLocal, *, thread_id: str) -> list[str]:
    with SessionLocal() as db:
        messages = db.scalars(
            select(Message).where(Message.thread_id == uuid.UUID(thread_id)).order_by(Message.created_at.asc())
        ).all()
        return [
            str(part.get("text") or "")
            for message in messages
            for part in message.content or []
            if isinstance(part, dict) and part.get("type") == "text"
        ]


def _latest_card(SessionLocal, *, thread_id: str) -> dict:
    with SessionLocal() as db:
        messages = db.scalars(
            select(Message).where(Message.thread_id == uuid.UUID(thread_id)).order_by(Message.created_at.desc())
        ).all()
        for message in messages:
            for part in reversed(message.content or []):
                if isinstance(part, dict) and part.get("type") == "card":
                    return part
    raise AssertionError("card not found")


@pytest.fixture()
def redis_session_state(monkeypatch):
    pytest.importorskip("redis")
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

    monkeypatch.setattr(deferred_queue, "get_session_state", lambda: state)
    monkeypatch.setattr(immersion_node, "get_session_state", lambda: state)
    yield state
    for key in state.redis.scan_iter(f"{namespace}:*"):
        state.redis.delete(key)


def test_conversation_chat_route_uses_v4_pro_tool_schema_and_persists_message(
    sqlite_engine,
    monkeypatch,
):
    _, SessionLocal = sqlite_engine
    _patch_sessions(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    captured: dict = {}

    async def fake_chat_completion_tool(**kwargs):
        captured.update(kwargs)
        system_prompt = kwargs["messages"][0]["content"]
        assert kwargs["model"] == "deepseek-v4-pro"
        assert kwargs["tools"] == conversation_module.CONVERSATION_TOOL_SCHEMA
        assert kwargs["tool_choice"] == conversation_module.CONVERSATION_TOOL_CHOICE
        assert "Coach persona: balanced" in system_prompt
        assert "Always call exactly one tool" in system_prompt
        return deepseek.ToolCall(
            name="push_chat_message",
            arguments={"chat_message": "可以，今天先降强度，做一组 20 分钟轻量练习。"},
        )

    monkeypatch.setattr(conversation_module.deepseek, "chat_completion_tool", fake_chat_completion_tool)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "route": "chat",
            "input_text": "今天不想写题",
        }
    )

    assert result["route_kind"] == "push_chat_message"
    assert result["conversation_tool"] == "push_chat_message"
    assert result["coach_persona"] == "balanced"
    assert result["persisted_events"][-1]["event_name"] == "message.end"
    assert _text_messages(SessionLocal, thread_id=thread_id) == [
        "可以，今天先降强度，做一组 20 分钟轻量练习。"
    ]
    assert "今天不想写题" in captured["messages"][-1]["content"]


def test_conversation_request_generate_card_dispatches_to_generator(
    sqlite_engine,
    monkeypatch,
):
    _, SessionLocal = sqlite_engine
    _patch_sessions(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)

    async def fake_chat_completion_tool(**_kwargs):
        return deepseek.ToolCall(
            name="request_generate_card",
            arguments={
                "target_card_type": "wrong_book_card",
                "generator_input": {
                    "kind": "card",
                    "due_today_count": 1,
                    "total_open_count": 3,
                    "recent_added_count": 1,
                },
                "reason": "review_due",
            },
        )

    monkeypatch.setattr(conversation_module.deepseek, "chat_completion_tool", fake_chat_completion_tool)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "route": "chat",
            "input_text": "我现在复习错题",
        }
    )

    card = _latest_card(SessionLocal, thread_id=thread_id)
    assert result["route_kind"] == "generate_card"
    assert result["conversation_tool"] == "request_generate_card"
    assert card["card_type"] == "wrong_book_card"
    assert card["payload"]["due_today_count"] == 1
    assert card["payload"]["total_open_count"] == 3


def test_conversation_defer_request_enqueues_without_stale_route(
    sqlite_engine,
    monkeypatch,
    redis_session_state,
):
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(conversation_module, "SessionLocal", SessionLocal)
    thread_id = _create_home_thread(SessionLocal)

    async def fake_chat_completion_tool(**_kwargs):
        return deepseek.ToolCall(
            name="defer_request",
            arguments={
                "reason": "wait_current_card",
                "event": {"event_type": "proactive", "input_text": "讲一下 B 树"},
            },
        )

    monkeypatch.setattr(conversation_module.deepseek, "chat_completion_tool", fake_chat_completion_tool)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "route": "chat",
            "input_text": "先等等",
        }
    )

    assert result["route_kind"] == "defer"
    assert result["deferred"] is True
    assert result["deferred_queue_depth"] == 1

    events = deferred_queue.drain_deferred_queue(42)
    assert len(events) == 1
    assert events[0]["input_text"] == "讲一下 B 树"
    assert events[0]["event"]["event_type"] == "proactive"
    assert "route" not in events[0]
    assert "route_kind" not in events[0]
