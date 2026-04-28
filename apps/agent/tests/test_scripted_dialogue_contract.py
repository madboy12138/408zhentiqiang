"""Scripted-LLM 端到端契约: 只断 assistant 文本与卡片的最终内容, 不断 LangGraph 内部状态字段或 LLM 调用方法序列。"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from importlib import import_module
from pathlib import Path

from sqlalchemy import select

from app.models import Message, StudyPlan, Thread
from app.orchestrator.graph import build_agent_graph
from app.services.home_context_service import build_home_context_snapshot
from app.services.plan.candidates import (
    LOW_PRACTICE_SCORE_SOURCE,
    upsert_review_task_candidate,
)
from tests.fakes import ScriptedLLM


SCRIPT_DIR = Path(__file__).parent / "fixtures" / "llm_scripts"


class _NoImmersionState:
    def get_immersion_lock(self, _user_id: int):
        return None


def _patch_graph_runtime(monkeypatch, SessionLocal) -> None:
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


def _assistant_text_messages(SessionLocal, *, thread_id: str) -> list[str]:
    with SessionLocal() as db:
        messages = db.scalars(
            select(Message)
            .where(Message.thread_id == uuid.UUID(thread_id), Message.role == "assistant")
            .order_by(Message.created_at.asc())
        ).all()
        return [
            str(part.get("text") or "")
            for message in messages
            for part in message.content or []
            if isinstance(part, dict) and part.get("type") == "text"
        ]


def _cards(SessionLocal, *, thread_id: str, card_type: str | None = None) -> list[dict]:
    with SessionLocal() as db:
        messages = db.scalars(
            select(Message)
            .where(Message.thread_id == uuid.UUID(thread_id), Message.role == "assistant")
            .order_by(Message.created_at.asc())
        ).all()
        cards: list[dict] = []
        for message in messages:
            for part in message.content or []:
                if not isinstance(part, dict) or part.get("type") != "card":
                    continue
                if card_type is not None and part.get("card_type") != card_type:
                    continue
                cards.append(part)
        return cards


def test_scripted_llm_drives_graph_chat_turn_and_persists_message(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_graph_runtime(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    scripted_llm = ScriptedLLM.from_file(SCRIPT_DIR / "graph_chat_turn_smoke.json")
    scripted_llm.patch_deepseek(monkeypatch)

    build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "今天不想写题",
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert _assistant_text_messages(SessionLocal, thread_id=thread_id) == [
        "可以，今天先降强度，先做一个 10 分钟复盘。"
    ]
    scripted_llm.assert_all_used()


def test_scripted_llm_drives_multi_turn_chat_then_wrong_book_card(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_graph_runtime(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    scripted_llm = ScriptedLLM.from_file(SCRIPT_DIR / "graph_multi_turn_chat_card_flow.json")
    scripted_llm.patch_deepseek(monkeypatch)
    graph = build_agent_graph()

    graph.invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "今天不想写题",
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )
    graph.invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "那就复习错题吧",
            "conversation_history": [
                {"role": "user", "content": "今天不想写题"},
                {"role": "assistant", "content": "可以，今天先降强度。"},
            ],
            "user_context": {
                "wrong_book": {
                    "due_today_count": 2,
                    "total_open_count": 5,
                    "recent_added_count": 1,
                }
            },
        }
    )

    wrong_book_cards = _cards(SessionLocal, thread_id=thread_id, card_type="wrong_book_card")
    assert _assistant_text_messages(SessionLocal, thread_id=thread_id) == [
        "可以，今天先降强度。我们只复盘一道错题，做完就收。",
        "这是错题复习入口，先看今天最值得处理的部分。",
    ]
    assert len(wrong_book_cards) == 1
    assert wrong_book_cards[0]["state"] == "active"
    assert wrong_book_cards[0]["payload"] == {
        "due_today_count": 2,
        "total_open_count": 5,
        "recent_added_count": 1,
    }
    scripted_llm.assert_all_used()


def test_scripted_llm_drives_concept_followup_card(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_graph_runtime(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    scripted_llm = ScriptedLLM.from_file(SCRIPT_DIR / "graph_concept_followup_card_flow.json")
    scripted_llm.patch_deepseek(monkeypatch)

    build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "讲一下数组与顺序表",
            "user_context": {"current_plan": {"point_ids": ["ds.linear.array"]}},
        }
    )

    concept_cards = _cards(SessionLocal, thread_id=thread_id, card_type="concept_explanation_card")
    assert len(concept_cards) == 1
    card = concept_cards[0]
    assert card["payload"]["point_id"] == "ds.linear.array"
    assert card["payload"]["point_name"] == "数组与顺序表"
    assert card["payload"]["subject"] == "DS"
    assert "随机访问" in card["payload"]["explanation_md"]
    scripted_llm.assert_all_used()


def _seed_active_plan_with_review_candidate(SessionLocal) -> None:
    today = date.today()
    target = today + timedelta(days=1)
    with SessionLocal() as db:
        plan = StudyPlan(
            user_id=42,
            valid_from=today,
            valid_to=today + timedelta(days=7),
            is_active=True,
            generation_context_json={"rationale": "test"},
        )
        db.add(plan)
        db.flush()
        upsert_review_task_candidate(
            db,
            user_id=42,
            source=LOW_PRACTICE_SCORE_SOURCE,
            payload={
                "source": LOW_PRACTICE_SCORE_SOURCE,
                "session_id": "sess-3a",
                "source_ref_id": "sess-3a",
                "section": "DS",
                "target_date": target.isoformat(),
                "question_uids": ["q-sess-3a"],
                "wrong_question_uids": ["q-sess-3a"],
                "point_ids": ["ds.linear.array"],
                "title": "复习: 数组与顺序表",
                "estimated_minutes": 20,
            },
        )
        db.commit()


def test_scripted_llm_user_message_carries_plan_adjustment_when_user_plans_tomorrow(
    sqlite_engine, monkeypatch
) -> None:
    _, SessionLocal = sqlite_engine
    _patch_graph_runtime(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    _seed_active_plan_with_review_candidate(SessionLocal)

    with SessionLocal() as db:
        user_context = build_home_context_snapshot(db, user_id=42)
    user_context["user_profile"]["coach_persona"] = "balanced"

    scripted_llm = ScriptedLLM.from_file(SCRIPT_DIR / "graph_plan_adjustment_dialog_smoke.json")
    scripted_llm.patch_deepseek(monkeypatch)

    build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "明天怎么安排",
            "user_context": user_context,
        }
    )

    text_messages = _assistant_text_messages(SessionLocal, thread_id=thread_id)
    assert len(text_messages) == 1
    assert "数组与顺序表" in text_messages[0]
    scripted_llm.assert_all_used()
