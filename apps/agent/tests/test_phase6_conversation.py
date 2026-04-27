from __future__ import annotations

import uuid
from importlib import import_module

import pytest
from sqlalchemy import select

from app.core.config import AGENT_CONVERSATION_TASK, llm_task_model, settings
from app.models import Message, Thread
from app.orchestrator import deferred_queue
from app.orchestrator.graph import build_agent_graph
from app.orchestrator.nodes import conversation as conversation_module
from app.orchestrator.nodes import router as router_module
from app.services import deepseek


class _NoImmersionState:
    def get_immersion_lock(self, _user_id: int):
        return None


def _patch_sessions(monkeypatch, SessionLocal) -> None:
    persist_module = import_module("app.orchestrator.nodes.persist")
    immersion_module = import_module("app.orchestrator.nodes.immersion")
    monkeypatch.setattr(persist_module, "SessionLocal", SessionLocal)
    monkeypatch.setattr(immersion_module, "get_session_state", lambda: _NoImmersionState())


def _create_home_thread(SessionLocal) -> str:
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home")
        db.add(thread)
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


def test_conversation_chat_route_uses_v4_pro_push_tool_schema_and_persists_message(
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
        expected_model = llm_task_model(AGENT_CONVERSATION_TASK)
        assert kwargs["model"] == expected_model
        assert kwargs["tools"] == conversation_module.CONVERSATION_TOOL_SCHEMA
        assert kwargs["tool_choice"] == conversation_module.CONVERSATION_TOOL_CHOICE
        assert kwargs["thinking"] == conversation_module._conversation_thinking(
            expected_model
        )
        assert "Coach persona: balanced" in system_prompt
        assert "Always call exactly one tool: push_chat_message" in system_prompt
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
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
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


def test_router_generate_card_dispatches_to_generator(
    sqlite_engine,
    monkeypatch,
):
    _, SessionLocal = sqlite_engine
    _patch_sessions(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)

    async def fake_chat_completion_json(**kwargs):
        assert kwargs["tool_choice"] == router_module.ROUTER_TOOL_CHOICE
        assert "User context JSON" in kwargs["messages"][-1]["content"]
        return {
            "route_kind": "generate_card",
            "target_card_type": "wrong_book_card",
            "generator_input": {
                "kind": "card",
                "due_today_count": 1,
                "total_open_count": 3,
                "recent_added_count": 1,
            },
            "reason": "review_due",
        }

    monkeypatch.setattr(router_module.deepseek, "chat_completion_json", fake_chat_completion_json)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "我现在复习错题",
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    card = _latest_card(SessionLocal, thread_id=thread_id)
    assert result["route_kind"] == "generate_card"
    assert card["card_type"] == "wrong_book_card"
    assert card["payload"]["due_today_count"] == 1
    assert card["payload"]["total_open_count"] == 3


def test_router_truncates_long_llm_reason_before_validation(
    sqlite_engine,
    monkeypatch,
):
    _, SessionLocal = sqlite_engine
    _patch_sessions(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    long_reason = "r" * 500

    async def fake_chat_completion_json(**_kwargs):
        return {
            "route_kind": "generate_card",
            "target_card_type": "wrong_book_card",
            "generator_input": {
                "kind": "card",
                "due_today_count": 1,
                "total_open_count": 3,
                "recent_added_count": 1,
            },
            "reason": long_reason,
        }

    monkeypatch.setattr(router_module.deepseek, "chat_completion_json", fake_chat_completion_json)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "我现在复习错题",
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert result["route_kind"] == "generate_card"
    assert result["route"]["reason"] == long_reason[: router_module.ROUTER_REASON_MAX_LENGTH]


def test_router_defer_request_enqueues_without_stale_route(
    sqlite_engine,
    monkeypatch,
    redis_session_state,
):
    _, SessionLocal = sqlite_engine
    thread_id = _create_home_thread(SessionLocal)

    async def fake_chat_completion_json(**kwargs):
        assert "Current card JSON" in kwargs["messages"][-1]["content"]
        return {"route_kind": "defer", "reason": "wait_current_card"}

    monkeypatch.setattr(router_module.deepseek, "chat_completion_json", fake_chat_completion_json)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "event_type": "proactive",
            "event": {"event_type": "proactive", "input_text": "讲一下 B 树"},
            "input_text": "讲一下 B 树",
            "current_card": {"card_type": "question_card", "card_id": "question-card-1", "state": "active"},
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert result["route_kind"] == "defer"
    assert result["deferred"] is True
    assert result["deferred_queue_depth"] == 1
    assert result["deferred_reason"] == "router:wait_current_card"

    events = deferred_queue.drain_deferred_queue(42)
    assert len(events) == 1
    assert events[0]["input_text"] == "讲一下 B 树"
    assert events[0]["event"]["event_type"] == "proactive"
    assert "route" not in events[0]
    assert "route_kind" not in events[0]


def test_conversation_persona_prompt_comes_from_user_context(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    _patch_sessions(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    captured_prompts: list[str] = []

    async def fake_chat_completion_tool(**kwargs):
        captured_prompts.append(kwargs["messages"][0]["content"])
        return deepseek.ToolCall(
            name="push_chat_message",
            arguments={"chat_message": "你不是没戏，是现在这一块还没拆开。先做 20 分钟。"},
        )

    monkeypatch.setattr(conversation_module.deepseek, "chat_completion_tool", fake_chat_completion_tool)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "route": "chat",
            "input_text": "我是不是太菜了",
            "coach_persona": "gentle",
            "user_context": {"user_profile": {"coach_persona": "sparring"}},
        }
    )

    assert result["coach_persona"] == "sparring"
    assert "Coach persona: sparring" in captured_prompts[0]
    assert "Coach persona: gentle" not in captured_prompts[0]


def test_conversation_prompts_include_three_personas_and_buffer_examples():
    assert set(conversation_module.PERSONA_PROMPTS) == {"gentle", "sparring", "balanced"}

    for persona in ("gentle", "sparring", "balanced"):
        prompt = conversation_module._system_prompt(persona)
        assert f"Coach persona: {persona}" in prompt
        assert "Conversation buffer few-shots" in prompt
        assert "Self-doubt" in prompt
        assert "User-model conflict" in prompt
        assert "Low mood" in prompt
        assert "Always call exactly one tool" in prompt


def test_conversation_unsupported_tool_falls_back_to_push_chat_message(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    _patch_sessions(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)

    async def fake_chat_completion_tool(**_kwargs):
        return deepseek.ToolCall(name="ask_for_clarification", arguments={})

    monkeypatch.setattr(conversation_module.deepseek, "chat_completion_tool", fake_chat_completion_tool)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "route": "chat",
            "input_text": "随便聊聊",
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert result["route_kind"] == "push_chat_message"
    assert result["conversation_tool"] == "push_chat_message"
    assert result["chat_message"] == conversation_module.FALLBACK_CHAT_MESSAGE
    assert result["route"]["fallback"] is True


def test_conversation_tool_arg_validation_error_falls_back(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    _patch_sessions(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)

    async def fake_chat_completion_tool(**_kwargs):
        return deepseek.ToolCall(
            name="push_chat_message",
            arguments={"chat_message": ""},
        )

    monkeypatch.setattr(conversation_module.deepseek, "chat_completion_tool", fake_chat_completion_tool)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "route": "chat",
            "input_text": "试试看",
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert result["route_kind"] == "push_chat_message"
    assert result["chat_message"] == conversation_module.FALLBACK_CHAT_MESSAGE
    assert result["route"]["fallback"] is True


def test_conversation_llm_error_falls_back(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    _patch_sessions(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)

    async def failing_tool_call(**_kwargs):
        raise deepseek.DeepSeekError("timeout", "LLM request timed out")

    monkeypatch.setattr(conversation_module.deepseek, "chat_completion_tool", failing_tool_call)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "route": "chat",
            "input_text": "再问一次",
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert result["route_kind"] == "push_chat_message"
    assert result["chat_message"] == conversation_module.FALLBACK_CHAT_MESSAGE
    assert result["route"]["reason"].startswith("llm_error:")
