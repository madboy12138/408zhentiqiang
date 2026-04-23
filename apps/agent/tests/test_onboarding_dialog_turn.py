from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta
from uuid import uuid4

from sqlalchemy import func, select

from app.cards.self_assessment import SELF_ASSESSMENT_EXAM_CODE
from app.models import DiagnosticTest, Message, PlanGeneration, SelfAssessment, StudyPlan, Thread
from app.services import background_tasks, deepseek
from app.services.onboarding_dialog_service import run_onboarding_turn
from tests.helpers import auth_headers, create_home_thread


def _patch_onboarding_session(monkeypatch, SessionLocal) -> None:
    monkeypatch.setattr("app.services.onboarding_dialog_service.SessionLocal", SessionLocal)


def _seed_home_user_message(SessionLocal, *, text: str, user_id: int = 42):
    with SessionLocal() as db:
        thread = Thread(user_id=user_id, kind="home", parent_thread_id=None, title=None)
        db.add(thread)
        db.flush()
        message = Message(
            thread_id=thread.id,
            user_id=user_id,
            role="user",
            content=[{"type": "text", "text": text}],
            meta={},
        )
        db.add(message)
        db.commit()
        return thread.id, message.id


def _assistant_messages(SessionLocal, *, user_id: int = 42) -> list[Message]:
    with SessionLocal() as db:
        return db.scalars(
            select(Message)
            .where(Message.user_id == user_id, Message.role == "assistant")
            .order_by(Message.created_at.asc(), Message.id.asc())
        ).all()


async def _fake_chat_result(**_kwargs) -> dict:
    return {
        "reply_text": "好的,我会按 408 来了解你的基础。",
        "target_intent": "clarify",
        "slots": [],
        "next_chip_set": "level_math_eng",
        "ready_for_diagnostic": False,
        "declined_408": False,
    }


def test_routing_picks_onboarding_runner_for_self_assessment_stage(app_client, sqlite_engine, monkeypatch) -> None:
    onboarding_calls = []
    orchestrator_calls = []

    async def fake_onboarding(**kwargs):
        onboarding_calls.append(kwargs)

    async def fake_orchestrator(**kwargs):
        orchestrator_calls.append(kwargs)

    monkeypatch.setattr("app.api.v1.threads.run_onboarding_turn", fake_onboarding)
    monkeypatch.setattr("app.api.v1.threads.run_orchestrated_turn", fake_orchestrator)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    thread = create_home_thread(app_client)

    response = app_client.post(
        f"/api/v1/threads/{thread['id']}/messages",
        json={"role": "user", "content": [{"type": "text", "text": "考研 408"}], "idempotency_key": str(uuid4())},
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert len(onboarding_calls) == 1
    assert orchestrator_calls == []


def test_routing_picks_orchestrator_when_onboarding_completed(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    today = date.today()
    with SessionLocal() as db:
        db.add(
            StudyPlan(
                user_id=42,
                valid_from=today,
                valid_to=today + timedelta(days=13),
                is_active=True,
            )
        )
        db.commit()

    onboarding_calls = []
    orchestrator_calls = []

    async def fake_onboarding(**kwargs):
        onboarding_calls.append(kwargs)

    async def fake_orchestrator(**kwargs):
        orchestrator_calls.append(kwargs)

    monkeypatch.setattr("app.api.v1.threads.run_onboarding_turn", fake_onboarding)
    monkeypatch.setattr("app.api.v1.threads.run_orchestrated_turn", fake_orchestrator)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    thread = create_home_thread(app_client)

    response = app_client.post(
        f"/api/v1/threads/{thread['id']}/messages",
        json={"role": "user", "content": [{"type": "text", "text": "今天学什么"}], "idempotency_key": str(uuid4())},
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert onboarding_calls == []
    assert len(orchestrator_calls) == 1


def test_declines_non_408_target(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(SessionLocal, text="我要准备雅思")

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "目前只支持 408 考研备考。",
            "target_intent": "out_of_scope",
            "slots": [],
            "next_chip_set": "none",
            "ready_for_diagnostic": False,
            "declined_408": True,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        assessment_count = db.scalar(select(func.count()).select_from(SelfAssessment))
        messages = db.scalars(select(Message).where(Message.role == "assistant")).all()
        card_count = sum(
            1
            for message in messages
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("type") == "card"
        )
    assistant = _assistant_messages(SessionLocal)[0]
    assert "只支持 408" in assistant.content[0]["text"]
    assert assessment_count == 0
    assert card_count == 0


def test_partial_slot_persists_ds_only(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(SessionLocal, text="数据结构有点基础")

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "收到,再说说计算机组成和操作系统基础。",
            "target_intent": "fill_sections",
            "slots": [{"section": "DS", "level": "basic", "notes": "有点基础"}],
            "next_chip_set": "level_co_os_cn",
            "ready_for_diagnostic": False,
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        rows = db.scalars(select(SelfAssessment).where(SelfAssessment.user_id == 42)).all()
        diagnostic_count = db.scalar(select(func.count()).select_from(DiagnosticTest))
    assert [(row.section, row.self_level) for row in rows] == [("DS", "basic")]
    assert diagnostic_count == 0


def test_full_four_sections_triggers_diagnostic(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(SessionLocal, text="四门专业课都学过一点基础")

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "基础信息够了,可以开始 8 题诊断。",
            "target_intent": "fill_sections",
            "slots": [
                {"section": "DS", "level": "basic"},
                {"section": "CO", "level": "basic"},
                {"section": "OS", "level": "basic"},
                {"section": "CN", "level": "basic"},
            ],
            "next_chip_set": "skip_or_diag",
            "ready_for_diagnostic": True,
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        assessment_count = db.scalar(select(func.count()).select_from(SelfAssessment))
        diagnostic_count = db.scalar(select(func.count()).select_from(DiagnosticTest))
        card_messages = db.scalars(select(Message).where(Message.role == "assistant").order_by(Message.created_at.asc())).all()
    assert assessment_count == 4
    assert diagnostic_count == 1
    assert card_messages[-1].content[0]["card_type"] == "diagnostic_test"


def test_skip_to_plan_intent_emits_plan_card(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    monkeypatch.setattr("app.services.plan_service.background_tasks.submit", lambda _factory: None)
    thread_id, message_id = _seed_home_user_message(SessionLocal, text="直接给我计划")

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "可以,先给你生成低置信度计划。",
            "target_intent": "skip_to_plan",
            "slots": [],
            "next_chip_set": "none",
            "ready_for_diagnostic": False,
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        generation_count = db.scalar(select(func.count()).select_from(PlanGeneration))
        messages = db.scalars(select(Message).where(Message.role == "assistant").order_by(Message.created_at.asc())).all()
    assert generation_count == 1
    assert messages[-1].content[0]["card_type"] == "plan_card"
    assert messages[-1].content[0]["payload"]["confidence_level"] == "low"


def test_prompt_contains_existing_slots_and_history(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    captured = {}
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home", parent_thread_id=None, title=None)
        db.add(thread)
        db.flush()
        db.add(
            SelfAssessment(
                user_id=42,
                exam_code=SELF_ASSESSMENT_EXAM_CODE,
                section="DS",
                self_level="basic",
                notes="链表不熟",
            )
        )
        db.add(Message(thread_id=thread.id, user_id=42, role="assistant", content=[{"type": "text", "text": "先聊基础"}], meta={}))
        user_message = Message(
            thread_id=thread.id,
            user_id=42,
            role="user",
            content=[{"type": "text", "text": "计组有点基础"}],
            meta={},
        )
        db.add(user_message)
        db.commit()
        thread_id = thread.id
        message_id = user_message.id

    async def fake_chat_completion_json(**kwargs):
        captured["messages"] = kwargs["messages"]
        return await _fake_chat_result()

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    payload = json.loads(captured["messages"][1]["content"])
    assert "408 考研" in captured["messages"][0]["content"]
    assert payload["already_filled_sections"] == [{"section": "DS", "level": "basic", "notes": "链表不熟"}]
    assert {"role": "assistant", "text": "先聊基础"} in payload["conversation_history"]
    assert payload["user_turn_text"] == "计组有点基础"


def test_llm_validation_error_falls_back_to_clarify_reply(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(SessionLocal, text="我想准备 408")

    async def fake_chat_completion_json(**_kwargs):
        return {"target_intent": "fill_sections"}

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        assessment_count = db.scalar(select(func.count()).select_from(SelfAssessment))
    assistant = _assistant_messages(SessionLocal)[0]
    assert assistant.content[0]["text"] == "我没太听明白,你能再说一次吗?"
    assert assessment_count == 0


def test_short_chip_click_does_not_persist_slots_even_if_llm_hallucinates(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(SessionLocal, text="考研 408")

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "好的,你是准备 408。",
            "target_intent": "confirm_408",
            "slots": [{"section": "DS", "level": "basic"}],
            "next_chip_set": "level_math_eng",
            "ready_for_diagnostic": False,
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        assessment_count = db.scalar(select(func.count()).select_from(SelfAssessment))
    assert assessment_count == 0
