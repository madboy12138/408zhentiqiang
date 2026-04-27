from __future__ import annotations

import uuid
from importlib import import_module
from pathlib import Path

from sqlalchemy import select

from app.models import Message, Thread
from app.orchestrator.graph import build_agent_graph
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


def test_scripted_llm_drives_graph_chat_turn_and_persists_message(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_graph_runtime(monkeypatch, SessionLocal)
    thread_id = _create_home_thread(SessionLocal)
    scripted_llm = ScriptedLLM.from_file(SCRIPT_DIR / "graph_chat_turn_smoke.json")
    scripted_llm.patch_deepseek(monkeypatch)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "今天不想写题",
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert result["route_kind"] == "push_chat_message"
    assert result["conversation_tool"] == "push_chat_message"
    assert result["persisted_events"][-1]["event_name"] == "message.end"
    assert _assistant_text_messages(SessionLocal, thread_id=thread_id) == [
        "可以，今天先降强度，先做一个 10 分钟复盘。"
    ]
    assert [call["method"] for call in scripted_llm.calls] == [
        "chat_completion_json",
        "chat_completion_tool",
    ]
    scripted_llm.assert_all_used()
