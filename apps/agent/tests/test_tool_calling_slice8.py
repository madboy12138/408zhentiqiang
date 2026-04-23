from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, select

from app.cards.home_ask_agent_card import build_home_ask_agent_card
from app.core.config import settings
from app.models import Message, PlanTask, StudyPlan, Thread, ThreadEvent, UserKnowledgeState
from app.services import background_tasks, deepseek, inline_service
from app.services.inline import tool_runner
from app.services.thread_events import emit_assistant_message
from app.services.tools import lookup, to_deepseek_tools
from tests.helpers import auth_headers, create_home_thread, find_first_card, patch_inline_session_local, post_card_action, read_thread_stream


def _today():
    return datetime.now(UTC).date()


def _create_active_plan(SessionLocal, *, user_id: int = 42) -> None:
    today = _today()
    with SessionLocal() as db:
        plan = StudyPlan(
            user_id=user_id,
            valid_from=today,
            valid_to=today,
            is_active=True,
            generation_context_json={"rationale": "测试计划"},
        )
        db.add(plan)
        db.flush()
        db.add_all(
            [
                PlanTask(
                    plan_id=plan.id,
                    user_id=user_id,
                    date=today,
                    section="DS",
                    task_type="practice",
                    task_source="auto",
                    point_ids=["408-DS-2-1"],
                    estimated_minutes=30,
                    title="线性表练习",
                    sort_order=1,
                ),
                PlanTask(
                    plan_id=plan.id,
                    user_id=user_id,
                    date=today,
                    section="OS",
                    task_type="review",
                    task_source="auto",
                    point_ids=["408-OS-1-1"],
                    estimated_minutes=20,
                    title="进程错题复习",
                    sort_order=2,
                    completed_at=datetime.now(UTC),
                ),
            ]
        )
        db.add_all(
            [
                UserKnowledgeState(user_id=user_id, point_id="408-OS-1-1", mastery_score=0.1, confidence=0.5),
                UserKnowledgeState(user_id=user_id, point_id="408-DS-2-1", mastery_score=0.2, confidence=0.6),
                UserKnowledgeState(user_id=user_id, point_id="408-CN-1-1", mastery_score=0.3, confidence=0.7),
            ]
        )
        db.commit()


def _run_background_orchestrator(monkeypatch, SessionLocal, fake_stream) -> None:
    patch_inline_session_local(monkeypatch, SessionLocal)

    def run_now(coro_factory):
        asyncio.run(coro_factory())

    monkeypatch.setattr(background_tasks, "submit", run_now)
    monkeypatch.setattr(deepseek, "stream_chat_completion", fake_stream)


def _seed_home_ask_agent_card(SessionLocal, *, home_thread_id: str, user_id: int = 42) -> None:
    # v2.3 附录 B.9.3: home_ask_agent_card 不再自动 emit；测试需要触发 ask_agent 时手动注入历史卡。
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == UUID(home_thread_id)))
        emit_assistant_message(db, thread=thread, content=[build_home_ask_agent_card(user_id=user_id)])
        db.commit()


def _open_home_inline(app_client, SessionLocal) -> str:
    _create_active_plan(SessionLocal)
    home = create_home_thread(app_client)
    read_thread_stream(app_client, thread_id=home["id"])
    _seed_home_ask_agent_card(SessionLocal, home_thread_id=home["id"])
    card = find_first_card(SessionLocal, card_type="home_ask_agent_card")
    response = post_card_action(app_client, card_id=card["card_id"], action_id="ask_agent")
    assert response.status_code == 200
    return response.json()["result"]["thread_id"]


def _post_inline(app_client, inline_thread_id: str, text: str = "我今天有什么计划"):
    return app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": text}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )


def test_tool_registry_exports_two_read_only_tools() -> None:
    tools = to_deepseek_tools()
    names = {tool["function"]["name"] for tool in tools}

    assert names == {
        "get_today_plan",
        "get_mastery_summary",
        "classify_ad_hoc_intent",
        "fetch_concept_explanation",
        "write_learning_activity",
    }
    assert lookup("get_today_plan") is not None
    assert lookup("get_today_plan").is_side_effect is False
    assert lookup("get_mastery_summary").is_side_effect is False
    assert tools[0]["type"] == "function"
    assert "parameters" in tools[0]["function"]


def test_home_ask_agent_card_creates_reuses_thread_and_forced_error(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _create_active_plan(SessionLocal)
    home = create_home_thread(app_client)
    read_thread_stream(app_client, thread_id=home["id"])
    _seed_home_ask_agent_card(SessionLocal, home_thread_id=home["id"])
    card = find_first_card(SessionLocal, card_type="home_ask_agent_card")

    first = post_card_action(app_client, card_id=card["card_id"], action_id="ask_agent")
    second = post_card_action(app_client, card_id=card["card_id"], action_id="ask_agent")

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["result"]["thread_id"] == first.json()["result"]["thread_id"]
    with SessionLocal() as db:
        system_message = db.scalar(
            select(Message).where(Message.thread_id == UUID(first.json()["result"]["thread_id"]), Message.role == "system")
        )
        inline_count = db.scalar(select(func.count()).select_from(Thread).where(Thread.kind == "inline"))
    snapshot = system_message.meta["context_snapshot"]
    assert snapshot["source"] == "home"
    assert snapshot["user_profile"]["exam_code"] is None
    assert inline_count == 1

    monkeypatch.setattr(settings, "agent_force_action_error", "home_ask_agent_card.ask_agent")
    forced = post_card_action(app_client, card_id=card["card_id"], action_id="ask_agent")
    assert forced.status_code == 500
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Thread).where(Thread.kind == "inline")) == 1
    monkeypatch.setattr(settings, "agent_force_action_error", "")


def test_home_sticky_composer_endpoint_creates_reuses_home_inline(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home = create_home_thread(app_client)

    first = app_client.post(f"/api/v1/threads/{home['id']}/inline", headers=auth_headers())
    second = app_client.post(f"/api/v1/threads/{home['id']}/inline", headers=auth_headers())

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["kind"] == "inline"
    assert first.json()["parent_thread_id"] == home["id"]
    assert second.json()["id"] == first.json()["id"]
    with SessionLocal() as db:
        system_message = db.scalar(
            select(Message).where(Message.thread_id == UUID(first.json()["id"]), Message.role == "system")
        )
        inline_count = db.scalar(select(func.count()).select_from(Thread).where(Thread.kind == "inline"))

    snapshot = system_message.meta["context_snapshot"]
    assert snapshot["source"] == "home"
    assert snapshot["card_id"] == "home_sticky_composer"
    assert inline_count == 1


def test_home_orchestrated_turn_emits_tool_events_and_sanitizes_user_id(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine

    calls = []

    async def fake_stream_chat_completion(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            yield deepseek.StreamChunk(
                tool_call_delta=[
                    {
                        "index": 0,
                        "id": "call-plan",
                        "function": {"name": "get_today_plan", "arguments": '{"user_id":7}'},
                    }
                ],
                finish_reason="tool_calls",
            )
            return
        yield deepseek.StreamChunk(text_delta="今天有 2 项计划。", usage={"prompt": 3, "completion": 4}, finish_reason="stop")

    _run_background_orchestrator(monkeypatch, SessionLocal, fake_stream_chat_completion)
    inline_thread_id = _open_home_inline(app_client, SessionLocal)
    response = _post_inline(app_client, inline_thread_id)

    assert response.status_code == 200
    with SessionLocal() as db:
        events = db.scalars(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(inline_thread_id)).order_by(ThreadEvent.seq.asc())
        ).all()
        assistant = db.scalar(
            select(Message).where(Message.thread_id == UUID(inline_thread_id), Message.role == "assistant")
        )

    names = [event.event_name for event in events]
    assert "tool.call" in names
    assert "tool.result" in names
    tool_call = next(event for event in events if event.event_name == "tool.call")
    tool_result = next(event for event in events if event.event_name == "tool.result")
    assert tool_call.payload["name"] == "get_today_plan"
    assert "user_id" not in tool_call.payload["arguments"]
    assert tool_result.payload["error"] is None
    assert tool_result.payload["result"]["tasks_count"] == 2
    assert assistant.content == [{"type": "text", "text": "今天有 2 项计划。"}]
    assert assistant.meta["tool_rounds"][0]["status"] == "ok"
    assert calls[0]["tool_choice"] is None


def test_orchestrator_fourth_round_uses_tool_choice_none_only_after_three_tool_rounds(
    app_client,
    sqlite_engine,
    monkeypatch,
) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(settings, "tool_calling_max_rounds", 3)
    calls = []

    async def fake_stream_chat_completion(**kwargs):
        calls.append(kwargs)
        yield deepseek.StreamChunk(
            tool_call_delta=[
                {
                    "index": 0,
                    "id": f"call-{len(calls)}",
                    "function": {"name": "get_today_plan", "arguments": "{}"},
                }
            ],
            finish_reason="tool_calls",
        )

    _run_background_orchestrator(monkeypatch, SessionLocal, fake_stream_chat_completion)
    inline_thread_id = _open_home_inline(app_client, SessionLocal)
    response = _post_inline(app_client, inline_thread_id, text="一直查工具")

    assert response.status_code == 200
    assert len(calls) == 4
    assert [call["tool_choice"] for call in calls] == [None, None, None, "none"]
    assert [bool(call["tools"]) for call in calls] == [True, True, True, False]
    with SessionLocal() as db:
        end_event = db.scalars(
            select(ThreadEvent)
            .where(ThreadEvent.thread_id == UUID(inline_thread_id), ThreadEvent.event_name == "message.end")
            .order_by(ThreadEvent.seq.desc())
        ).first()
        tool_result_count = db.scalar(
            select(func.count()).select_from(ThreadEvent).where(
                ThreadEvent.thread_id == UUID(inline_thread_id),
                ThreadEvent.event_name == "tool.result",
            )
        )
    assert end_event.payload["stop_reason"] == "tool_rounds_exceeded"
    assert tool_result_count == 3


def test_orchestrator_stops_without_fourth_round_when_third_round_returns_text(
    app_client,
    sqlite_engine,
    monkeypatch,
) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(settings, "tool_calling_max_rounds", 3)
    calls = []

    async def fake_stream_chat_completion(**kwargs):
        calls.append(kwargs)
        if len(calls) <= 2:
            yield deepseek.StreamChunk(
                tool_call_delta=[
                    {
                        "index": 0,
                        "id": f"call-{len(calls)}",
                        "function": {"name": "get_today_plan", "arguments": "{}"},
                    }
                ],
                finish_reason="tool_calls",
            )
            return
        yield deepseek.StreamChunk(text_delta="第三轮直接回答。", finish_reason="stop")

    _run_background_orchestrator(monkeypatch, SessionLocal, fake_stream_chat_completion)
    inline_thread_id = _open_home_inline(app_client, SessionLocal)
    response = _post_inline(app_client, inline_thread_id, text="第三轮回答")

    assert response.status_code == 200
    assert len(calls) == 3
    assert [call["tool_choice"] for call in calls] == [None, None, None]


def test_tool_timeout_is_emitted_as_tool_result_error(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(settings, "tool_execution_timeout_seconds", 0.01)

    async def fake_stream_chat_completion(**kwargs):
        if kwargs.get("messages") and any(message.get("role") == "tool" for message in kwargs["messages"]):
            yield deepseek.StreamChunk(text_delta="工具超时，我先给出简短建议。", finish_reason="stop")
            return
        yield deepseek.StreamChunk(
            tool_call_delta=[
                {
                    "index": 0,
                    "id": "call-timeout",
                    "function": {"name": "get_today_plan", "arguments": "{}"},
                }
            ],
            finish_reason="tool_calls",
        )

    def slow_tool(**_kwargs):
        time.sleep(0.1)
        return {"ok": True}

    _run_background_orchestrator(monkeypatch, SessionLocal, fake_stream_chat_completion)
    monkeypatch.setattr(tool_runner, "_run_tool_executor", slow_tool)
    inline_thread_id = _open_home_inline(app_client, SessionLocal)
    response = _post_inline(app_client, inline_thread_id, text="模拟超时")

    assert response.status_code == 200
    with SessionLocal() as db:
        tool_result = db.scalar(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(inline_thread_id), ThreadEvent.event_name == "tool.result")
        )
    assert tool_result.payload["error"]["code"] == "tool_timeout"


def test_tool_argument_guard_errors_are_emitted(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(settings, "tool_arguments_max_chars", 20)

    async def fake_stream_chat_completion(**kwargs):
        if kwargs.get("messages") and any(message.get("role") == "tool" for message in kwargs["messages"]):
            yield deepseek.StreamChunk(text_delta="工具参数有问题。", finish_reason="stop")
            return
        yield deepseek.StreamChunk(
            tool_call_delta=[
                {
                    "index": 0,
                    "id": "call-large",
                    "function": {"name": "get_today_plan", "arguments": '{"value":"' + ("x" * 40) + '"}'},
                },
                {
                    "index": 1,
                    "id": "call-json",
                    "function": {"name": "get_today_plan", "arguments": "{invalid-json"},
                },
                {
                    "index": 2,
                    "id": "call-unknown",
                    "function": {"name": "invented_tool", "arguments": "{}"},
                },
            ],
            finish_reason="tool_calls",
        )

    _run_background_orchestrator(monkeypatch, SessionLocal, fake_stream_chat_completion)
    inline_thread_id = _open_home_inline(app_client, SessionLocal)
    response = _post_inline(app_client, inline_thread_id, text="模拟工具参数错误")

    assert response.status_code == 200
    with SessionLocal() as db:
        results = db.scalars(
            select(ThreadEvent)
            .where(ThreadEvent.thread_id == UUID(inline_thread_id), ThreadEvent.event_name == "tool.result")
            .order_by(ThreadEvent.seq.asc())
        ).all()
        assistant = db.scalar(
            select(Message).where(Message.thread_id == UUID(inline_thread_id), Message.role == "assistant")
        )

    assert [event.payload["error"]["code"] for event in results] == [
        "arguments_too_large",
        "invalid_arguments_json",
        "unknown_tool",
    ]
    assert [item["status"] for item in assistant.meta["tool_rounds"]] == ["error", "error", "error"]


def test_orchestrator_error_path_preserves_prior_tool_rounds(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    calls = []

    async def fake_stream_chat_completion(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            yield deepseek.StreamChunk(
                tool_call_delta=[
                    {
                        "index": 0,
                        "id": "call-before-timeout",
                        "function": {"name": "get_today_plan", "arguments": "{}"},
                    }
                ],
                finish_reason="tool_calls",
            )
            return
        raise deepseek.DeepSeekError("timeout", "DeepSeek 请求超时")

    _run_background_orchestrator(monkeypatch, SessionLocal, fake_stream_chat_completion)
    inline_thread_id = _open_home_inline(app_client, SessionLocal)
    response = _post_inline(app_client, inline_thread_id, text="第二轮 LLM 超时")

    assert response.status_code == 200
    with SessionLocal() as db:
        assistant = db.scalar(
            select(Message).where(Message.thread_id == UUID(inline_thread_id), Message.role == "assistant")
        )
        error_event = db.scalar(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(inline_thread_id), ThreadEvent.event_name == "error")
        )

    assert assistant.meta["error"]["code"] == "timeout"
    assert assistant.meta["tool_rounds"][0]["name"] == "get_today_plan"
    assert assistant.meta["tool_rounds"][0]["status"] == "ok"
    assert error_event.payload["code"] == "timeout"
