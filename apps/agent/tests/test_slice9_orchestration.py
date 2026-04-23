from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, select

from app.cards.home_ask_agent_card import build_home_ask_agent_card
from app.core.config import settings
from app.models import AdHocIntent, LearningActivity, Message, PlanTask, StudyPlan, Thread, ThreadEvent
from app.services import background_tasks, concept_service, deepseek, inline_service
from app.services.inline import tool_runner
from app.services.thread_events import emit_assistant_message
from app.services.tools import classify_ad_hoc_intent
from tests.helpers import auth_headers, create_home_thread, find_first_card, patch_inline_session_local, post_card_action, read_thread_stream


def _create_active_plan(SessionLocal) -> None:
    today = datetime.now(UTC).date()
    with SessionLocal() as db:
        plan = StudyPlan(
            user_id=42,
            valid_from=today,
            valid_to=today,
            is_active=True,
            generation_context_json={"source": "slice9-test"},
        )
        db.add(plan)
        db.flush()
        db.add(
            PlanTask(
                plan_id=plan.id,
                user_id=42,
                date=today,
                section="DS",
                task_type="practice",
                task_source="auto",
                point_ids=["ds.linear.array"],
                estimated_minutes=30,
                title="线性表",
                sort_order=1,
            )
        )
        db.commit()


def _seed_home_ask_agent_card(SessionLocal, *, home_thread_id: str) -> None:
    # v2.3 附录 B.9.3: home_ask_agent_card 不再自动 emit；测试需要触发 ask_agent action 时手动注入历史卡。
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == UUID(home_thread_id)))
        emit_assistant_message(db, thread=thread, content=[build_home_ask_agent_card(user_id=42)])
        db.commit()


def _open_inline_thread(app_client, SessionLocal) -> str:
    _create_active_plan(SessionLocal)
    home = create_home_thread(app_client)
    read_thread_stream(app_client, thread_id=home["id"])
    _seed_home_ask_agent_card(SessionLocal, home_thread_id=home["id"])
    card = find_first_card(SessionLocal, card_type="home_ask_agent_card")
    response = post_card_action(app_client, card_id=card["card_id"], action_id="ask_agent")
    assert response.status_code == 200
    return response.json()["result"]["thread_id"]


def test_orchestration_three_tool_chain_emits_card_delta_and_side_effects(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    patch_inline_session_local(monkeypatch, SessionLocal)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    monkeypatch.setattr(
        classify_ad_hoc_intent,
        "_run_classifier",
        lambda _query: {
            "intent_type": "learn_concept",
            "confidence": 0.94,
            "point_ids": ["ds.linear.array"],
            "normalized_query": "线性表",
            "out_of_scope": False,
        },
    )
    monkeypatch.setattr(
        concept_service,
        "generate_concept_explanation_via_llm",
        lambda *, point: "第一段：线性表。\n\n第二段：存储结构。",
    )
    calls = []

    async def fake_stream_chat_completion(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            yield deepseek.StreamChunk(text_delta="我先完整讲一遍线性表，然后再查工具。")
            yield deepseek.StreamChunk(
                tool_call_delta=[
                    {
                        "index": 0,
                        "id": "call-classify",
                        "function": {"name": "classify_ad_hoc_intent", "arguments": '{"query":"讲一下线性表"}'},
                    }
                ],
                finish_reason="tool_calls",
            )
            return
        if len(calls) == 2:
            yield deepseek.StreamChunk(text_delta="这里如果展示出来，就会和概念卡重复。")
            yield deepseek.StreamChunk(
                tool_call_delta=[
                    {
                        "index": 0,
                        "id": "call-fetch",
                        "function": {"name": "fetch_concept_explanation", "arguments": '{"point_id":"ds.linear.array"}'},
                    }
                ],
                finish_reason="tool_calls",
            )
            return
        if len(calls) == 3:
            yield deepseek.StreamChunk(text_delta="工具记录前不应该再讲一遍线性表。")
            yield deepseek.StreamChunk(
                tool_call_delta=[
                    {
                        "index": 0,
                        "id": "call-write",
                        "function": {
                            "name": "write_learning_activity",
                            "arguments": '{"type":"concept_explained","point_ids":["ds.linear.array"],"duration_ms":1500}',
                        },
                    }
                ],
                finish_reason="tool_calls",
            )
            return
        yield deepseek.StreamChunk(text_delta="线性表讲解已记录。", finish_reason="stop")

    monkeypatch.setattr(deepseek, "stream_chat_completion", fake_stream_chat_completion)
    inline_thread_id = _open_inline_thread(app_client, SessionLocal)
    response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "讲一下线性表"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )

    assert response.status_code == 200
    with SessionLocal() as db:
        events = db.scalars(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(inline_thread_id)).order_by(ThreadEvent.seq.asc())
        ).all()
        assistant = db.scalar(
            select(Message).where(Message.thread_id == UUID(inline_thread_id), Message.role == "assistant")
        )

    tool_results = [event for event in events if event.event_name == "tool.result"]
    card_deltas = [
        event for event in events if event.event_name == "content.delta" and event.payload.get("type") == "card"
    ]
    card_updates = [event for event in events if event.event_name == "card.update"]

    assert [event.payload["result"]["point_id"] for event in tool_results if event.payload["result"] and "point_id" in event.payload["result"]] == [
        "ds.linear.array"
    ]
    assert len(card_deltas) == 1
    assert card_deltas[0].payload["card"]["card_type"] == "concept_explanation_card"
    assert card_deltas[0].payload["card"]["payload"]["alignment"] == "pending"
    assert len(card_updates) == 1
    assert card_updates[0].payload["patch"]["payload"]["alignment"] == "aligned"
    assert [round_item["name"] for round_item in assistant.meta["tool_rounds"]] == [
        "classify_ad_hoc_intent",
        "fetch_concept_explanation",
        "write_learning_activity",
    ]
    assert assistant.content[0]["text"] == "线性表讲解已记录。"
    assert "完整讲一遍" not in assistant.content[0]["text"]
    assert "概念卡重复" not in assistant.content[0]["text"]
    assert "再讲一遍" not in assistant.content[0]["text"]
    assert assistant.meta["tool_rounds"][1]["side_effects"][0].startswith("concept_card_part_emitted:")
    assert assistant.meta["tool_rounds"][2]["side_effects"][0].startswith("learning_activity_written:")
    assert assistant.meta["tool_rounds"][2]["side_effects"][1].startswith("ad_hoc_intent_written:")
    assert assistant.meta["tool_rounds"][2]["side_effects"][2].startswith("concept_card_patched:")
    assert [call["timeout_seconds"] for call in calls] == [settings.inline_llm_timeout_seconds] * 4
    assert [call["idle_timeout_seconds"] for call in calls] == [settings.inline_llm_stream_idle_seconds] * 4


def test_fetch_concept_explanation_uses_tool_specific_timeout(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(settings, "tool_execution_timeout_seconds", 0.01)
    patch_inline_session_local(monkeypatch, SessionLocal)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    calls = []

    async def fake_stream_chat_completion(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            yield deepseek.StreamChunk(
                tool_call_delta=[
                    {
                        "index": 0,
                        "id": "call-fetch",
                        "function": {
                            "name": "fetch_concept_explanation",
                            "arguments": '{"point_id":"ds.linear.array"}',
                        },
                    }
                ],
                finish_reason="tool_calls",
            )
            return
        yield deepseek.StreamChunk(text_delta="工具没有被全局 timeout 误杀。", finish_reason="stop")

    def slow_fetch_executor(**_kwargs):
        time.sleep(0.05)
        return {"point_id": "ds.linear.array", "ok": True}

    monkeypatch.setattr(deepseek, "stream_chat_completion", fake_stream_chat_completion)
    monkeypatch.setattr(tool_runner, "_run_tool_executor", slow_fetch_executor)
    inline_thread_id = _open_inline_thread(app_client, SessionLocal)
    response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "讲一下线性表"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )

    assert response.status_code == 200
    with SessionLocal() as db:
        tool_result = db.scalar(
            select(ThreadEvent)
            .where(ThreadEvent.thread_id == UUID(inline_thread_id), ThreadEvent.event_name == "tool.result")
            .order_by(ThreadEvent.seq.asc())
        )

    assert tool_result.payload["error"] is None
    assert tool_result.payload["result"]["point_id"] == "ds.linear.array"


def test_orchestration_write_failure_rolls_back_learning_evidence_but_keeps_card(
    app_client,
    sqlite_engine,
    monkeypatch,
) -> None:
    _, SessionLocal = sqlite_engine
    patch_inline_session_local(monkeypatch, SessionLocal)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    monkeypatch.setattr(settings, "agent_force_action_error", "tool:write_learning_activity.fail")
    monkeypatch.setattr(
        classify_ad_hoc_intent,
        "_run_classifier",
        lambda _query: {
            "intent_type": "learn_concept",
            "confidence": 0.94,
            "point_ids": ["ds.linear.array"],
            "normalized_query": "线性表",
            "out_of_scope": False,
        },
    )
    monkeypatch.setattr(
        concept_service,
        "generate_concept_explanation_via_llm",
        lambda *, point: "第一段：线性表。\n\n第二段：存储结构。",
    )
    calls = []

    async def fake_stream_chat_completion(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            yield deepseek.StreamChunk(
                tool_call_delta=[
                    {
                        "index": 0,
                        "id": "call-classify",
                        "function": {"name": "classify_ad_hoc_intent", "arguments": '{"query":"讲一下线性表"}'},
                    }
                ],
                finish_reason="tool_calls",
            )
            return
        if len(calls) == 2:
            yield deepseek.StreamChunk(
                tool_call_delta=[
                    {
                        "index": 0,
                        "id": "call-fetch",
                        "function": {"name": "fetch_concept_explanation", "arguments": '{"point_id":"ds.linear.array"}'},
                    }
                ],
                finish_reason="tool_calls",
            )
            return
        if len(calls) == 3:
            yield deepseek.StreamChunk(
                tool_call_delta=[
                    {
                        "index": 0,
                        "id": "call-write",
                        "function": {
                            "name": "write_learning_activity",
                            "arguments": '{"type":"concept_explained","point_ids":["ds.linear.array"],"duration_ms":1500}',
                        },
                    }
                ],
                finish_reason="tool_calls",
            )
            return
        yield deepseek.StreamChunk(text_delta="讲解已展示，但记录失败。", finish_reason="stop")

    monkeypatch.setattr(deepseek, "stream_chat_completion", fake_stream_chat_completion)
    inline_thread_id = _open_inline_thread(app_client, SessionLocal)
    response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "讲一下线性表"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )

    assert response.status_code == 200
    with SessionLocal() as db:
        events = db.scalars(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(inline_thread_id)).order_by(ThreadEvent.seq.asc())
        ).all()
        assistant = db.scalar(
            select(Message).where(Message.thread_id == UUID(inline_thread_id), Message.role == "assistant")
        )
        activity_count = db.scalar(select(func.count()).select_from(LearningActivity))
        intent_count = db.scalar(select(func.count()).select_from(AdHocIntent))

    assert any(event.event_name == "content.delta" and event.payload.get("type") == "card" for event in events)
    write_result = [event for event in events if event.event_name == "tool.result"][-1]
    assert write_result.payload["error"]["code"] == "tool_failed"
    assert activity_count == 0
    assert intent_count == 0
    assert assistant.meta["tool_rounds"][2]["error_code"] == "tool_failed"
