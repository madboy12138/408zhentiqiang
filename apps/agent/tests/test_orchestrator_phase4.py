from __future__ import annotations

from datetime import date
from importlib import import_module
from uuid import UUID

import pytest
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import select

from app.generators import (
    PlanCardInput,
    PlanGenerator,
    PlanTaskInput,
    QuestionGenerator,
    QuestionInput,
    WrongBookGenerator,
    WrongBookInput,
)
from app.models import Message, Thread, ThreadEvent
from app.orchestrator.graph import build_agent_graph
from app.orchestrator.nodes import router as router_module
from app.services.thread_events import emit_assistant_message


@pytest.fixture(autouse=True)
def _patch_no_immersion(monkeypatch) -> None:
    from app.orchestrator.nodes import immersion as immersion_node

    class NoLockState:
        def get_immersion_lock(self, user_id: int):
            return None

    monkeypatch.setattr(immersion_node, "get_session_state", lambda: NoLockState())


def _patch_persist_session(monkeypatch, SessionLocal) -> None:
    persist_module = import_module("app.orchestrator.nodes.persist")
    monkeypatch.setattr(persist_module, "SessionLocal", SessionLocal)


def _create_home_thread(SessionLocal, *, user_id: int = 42) -> str:
    with SessionLocal() as db:
        thread = Thread(user_id=user_id, kind="home")
        db.add(thread)
        db.commit()
        return str(thread.id)


def _emit_card(SessionLocal, *, thread_id: str, card: dict, user_id: int = 42) -> dict:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == UUID(thread_id), Thread.user_id == user_id))
        assert thread is not None
        emit_assistant_message(db, thread=thread, content=[card])
        db.commit()
        return card


def _find_card(SessionLocal, *, card_id: str) -> dict:
    with SessionLocal() as db:
        messages = db.scalars(select(Message).order_by(Message.created_at.asc())).all()
        for message in messages:
            for part in message.content or []:
                if isinstance(part, dict) and str(part.get("card_id") or "") == card_id:
                    return part
    raise AssertionError("card not found")


def _latest_card(SessionLocal, *, card_type: str) -> dict:
    with SessionLocal() as db:
        messages = db.scalars(select(Message).order_by(Message.created_at.desc())).all()
        for message in messages:
            for part in reversed(message.content or []):
                if isinstance(part, dict) and part.get("card_type") == card_type:
                    return part
    raise AssertionError("card not found")


def _latest_event(SessionLocal, *, thread_id: str) -> ThreadEvent:
    with SessionLocal() as db:
        event = db.scalar(
            select(ThreadEvent)
            .where(ThreadEvent.thread_id == UUID(thread_id))
            .order_by(ThreadEvent.seq.desc())
        )
        assert event is not None
        return event


def _active_plan_card() -> dict:
    return PlanGenerator().generate_plan_card(
        PlanCardInput(
            plan_id="phase4-plan-adopt",
            valid_from=date(2026, 4, 24),
            valid_to=date(2026, 5, 7),
            rationale="按诊断结果先补数据结构。",
            tasks=[
                PlanTaskInput(
                    id="task-1",
                    date=date(2026, 4, 24),
                    section="DS",
                    task_type="practice",
                    title="线性表基础训练",
                    estimated_minutes=45,
                    point_ids=["408-DS-2-1"],
                )
            ],
        )
    )


def _active_question_card() -> dict:
    return QuestionGenerator().generate_question_card(
        QuestionInput(
            context="practice",
            mode="practice",
            session_id="practice-session-1",
            plan_task_id="task-1",
            sequence_number=1,
            total_questions=1,
            question_uid="phase4-question-1",
            exam_code="408",
            section="DS",
            title="线性表",
            stem="顺序表随机访问的时间复杂度是？",
            options=[
                {"key": "A", "text": "O(1)"},
                {"key": "B", "text": "O(n)"},
                {"key": "C", "text": "O(log n)"},
                {"key": "D", "text": "O(n log n)"},
            ],
            point_ids=["408-DS-2-1"],
        )
    )


def _active_wrong_book_card() -> dict:
    return WrongBookGenerator().generate_card(
        WrongBookInput(due_today_count=2, total_open_count=4, recent_added_count=1)
    )


def test_phase4_diagnostic_submit_generates_pending_plan(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    _patch_persist_session(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "source": "system",
            "target_card_type": "plan_card",
            "generator_input": {
                "kind": "pending",
                "generation_id": "generation-diagnostic-1",
                "diagnostic_test_id": "diagnostic-1",
                "rationale": "诊断已提交，正在生成学习计划。",
                "is_first_plan": True,
            },
        }
    )

    card = _latest_card(SessionLocal, card_type="plan_card")
    assert result["route_kind"] == "generate_card"
    assert card["state"] == "pending"
    assert card["payload"]["diagnostic_test_id"] == "diagnostic-1"
    assert card["payload"]["generation_id"] == "generation-diagnostic-1"
    assert result["persisted_events"][-1]["event_name"] == "message.end"


def test_phase4_plan_adopt_persists_card_update(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    _patch_persist_session(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    card = _emit_card(SessionLocal, thread_id=thread_id, card=_active_plan_card())

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "source": "system",
            "route": {"route_kind": "update_existing_card"},
            "card_id": card["card_id"],
            "current_card": card,
            "card_patch": {
                "state": "completed",
                "actions": [],
                "payload": {"adopted_at": "2026-04-24T10:00:00+00:00"},
            },
        }
    )

    patched = _find_card(SessionLocal, card_id=card["card_id"])
    assert patched["state"] == "completed"
    assert patched["payload"]["adopted_at"] == "2026-04-24T10:00:00+00:00"
    assert result["persisted_events"][0]["event_name"] == "card.update"


def test_phase4_practice_submit_dispatches_question_patch(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    _patch_persist_session(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    card = _emit_card(SessionLocal, thread_id=thread_id, card=_active_question_card())

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "source": "system",
            "route": {"route_kind": "update_existing_card"},
            "target_card_type": "question_card",
            "card_id": card["card_id"],
            "current_card": card,
            "generator_input": {
                "kind": "submit_patch",
                "selected": "A",
                "correct": True,
                "correct_answer": "A",
                "analysis": "顺序表支持按下标直接访问。",
                "time_spent_ms": 12000,
                "submitted_at": "2026-04-24T10:03:00+00:00",
                "mastered": True,
            },
        }
    )

    patched = _find_card(SessionLocal, card_id=card["card_id"])
    assert result["route_kind"] == "update_existing_card"
    assert patched["state"] == "submitted"
    assert patched["payload"]["selected"] == "A"
    assert patched["payload"]["analysis"] == "顺序表支持按下标直接访问。"
    assert patched["actions"][0]["action_id"] == "ask_agent"


def test_phase4_wrong_book_remove_updates_home_card(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    _patch_persist_session(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    card = _emit_card(SessionLocal, thread_id=thread_id, card=_active_wrong_book_card())

    build_agent_graph().invoke(
        {
            "user_id": 42,
            "source": "system",
            "route": {"route_kind": "update_existing_card"},
            "target_card_type": "wrong_book_card",
            "card_id": card["card_id"],
            "current_card": card,
            "generator_input": {
                "kind": "patch",
                "due_today_count": 0,
                "total_open_count": 0,
                "recent_added_count": 0,
            },
        }
    )

    patched = _find_card(SessionLocal, card_id=card["card_id"])
    event = _latest_event(SessionLocal, thread_id=thread_id)
    assert patched["state"] == "dismissed"
    assert patched["actions"] == []
    assert event.event_name == "card.update"


def test_phase4_proactive_retrospective_generates_card(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    _patch_persist_session(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "source": "system",
            "target_card_type": "daily_retrospective",
            "generator_input": {
                "kind": "card",
                "retrospective_id": "retro-2026-04-24",
                "local_date": "2026-04-24",
                "status": "active",
                "total_minutes": 90,
                "activity_count": 3,
                "plan_completion_rate": 0.75,
                "plan_tasks_snapshot": [{"title": "线性表基础训练", "completed": True}],
                "evidence": {"practice": 10},
                "deviation": {"rolled": 1},
                "mastery": {"DS": 0.1},
                "wrong_book": {"added": 2},
                "streak": {"days": 4},
                "agent_summary": {
                    "affirmation": "今天完成了主要任务。",
                    "issue": "仍有少量错题。",
                    "suggestion": "明天先复习错题。",
                },
                "next_day_suggestions": ["复习今日错题", "补 1 组顺序表选择题"],
            },
        }
    )

    card = _latest_card(SessionLocal, card_type="daily_retrospective")
    assert card["state"] == "active"
    assert card["payload"]["segments"]["header"]["total_minutes"] == 90
    assert card["payload"]["agent_summary"]["suggestion"] == "明天先复习错题。"
    content_delta_payloads = [
        event["payload"]
        for event in result["persisted_events"]
        if event["event_name"] == "content.delta"
    ]
    assert content_delta_payloads[0]["type"] == "text"
    assert content_delta_payloads[0]["text_delta"] == "今天的复盘我整理好了，先看这张总结卡。"
    assert content_delta_payloads[1]["type"] == "card"
    with SessionLocal() as db:
        message = db.scalar(select(Message).where(Message.thread_id == UUID(thread_id), Message.role == "assistant"))
    assert message.content[0] == {"type": "text", "text": "今天的复盘我整理好了，先看这张总结卡。"}
    assert message.content[1]["card_type"] == "daily_retrospective"
    assert result["persisted_events"][-1]["event_name"] == "message.end"


def test_phase4_generate_card_keeps_router_chat_message_before_card(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    _patch_persist_session(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "source": "user",
            "route": {
                "route_kind": "generate_card",
                "target_card_type": "plan_card",
                "chat_message": "我按当前节奏整理了一张计划卡，先看安排。",
                "generator_input": {
                    "kind": "card",
                    "plan_id": "phase4-router-plan",
                    "valid_from": "2026-04-24",
                    "valid_to": "2026-05-07",
                    "rationale": "按当前节奏先补数据结构。",
                    "tasks": [
                        {
                            "id": "task-router-1",
                            "date": "2026-04-24",
                            "section": "DS",
                            "task_type": "practice",
                            "title": "线性表基础训练",
                            "estimated_minutes": 45,
                            "point_ids": ["408-DS-2-1"],
                        }
                    ],
                },
            },
        }
    )

    content_delta_payloads = [
        event["payload"]
        for event in result["persisted_events"]
        if event["event_name"] == "content.delta"
    ]
    assert content_delta_payloads[0]["type"] == "text"
    assert content_delta_payloads[0]["text_delta"] == "我按当前节奏整理了一张计划卡，先看安排。"
    assert content_delta_payloads[1]["type"] == "card"
    with SessionLocal() as db:
        message = db.scalar(select(Message).where(Message.thread_id == UUID(thread_id), Message.role == "assistant"))
    assert message.content[0] == {"type": "text", "text": "我按当前节奏整理了一张计划卡，先看安排。"}
    assert message.content[1]["card_type"] == "plan_card"


def test_phase4_graph_mounts_checkpointer():
    graph = build_agent_graph(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "phase4-checkpoint"}}

    graph.invoke({"user_id": 42, "route": "noop", "metadata": {"probe": "saved"}}, config=config)
    snapshot = graph.get_state(config)

    assert snapshot.values["metadata"] == {"probe": "saved"}


def test_phase4_router_uses_deepseek_flash_tool_schema(monkeypatch):
    monkeypatch.setattr(router_module.settings, "deepseek_router_model", "deepseek-v4-flash")

    async def fake_chat_completion_json(**kwargs):
        assert kwargs["model"] == "deepseek-v4-flash"
        assert kwargs["tools"] == router_module.ROUTER_TOOL_SCHEMA
        assert kwargs["tool_choice"] == router_module.ROUTER_TOOL_CHOICE
        return {"route_kind": "push_chat_message", "chat_message": "收到，先看错题。"}

    monkeypatch.setattr(router_module.deepseek, "chat_completion_json", fake_chat_completion_json)

    result = router_module.router_node({"user_id": 42, "input_text": "今天先做什么？"})

    assert result["route_kind"] == "push_chat_message"
    assert result["chat_message"] == "收到，先看错题。"


def test_phase4_router_llm_error_falls_back_to_chat(monkeypatch):
    async def fake_chat_completion_json(**_kwargs):
        raise router_module.deepseek.DeepSeekError("invalid_json", "DeepSeek 返回的内容不是合法 JSON")

    monkeypatch.setattr(router_module.deepseek, "chat_completion_json", fake_chat_completion_json)

    result = router_module.router_node({"user_id": 42, "input_text": "你好"})

    assert result["route_kind"] == "chat"
    assert result["route"]["reason"] == "router_llm_error:DeepSeekError"
