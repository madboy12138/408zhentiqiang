from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, select

from app.cards.self_assessment import SELF_ASSESSMENT_EXAM_CODE
from app.models import DiagnosticTest, Message, PlanGeneration, SelfAssessment, StudyPlan, Thread, ThreadEvent, UserProfile
from app.services import background_tasks, deepseek
from app.services.onboarding_dialog_service import (
    ONBOARDING_CHIP_SETS,
    normalize_onboarding_turn_result,
    run_onboarding_turn,
)
from tests.helpers import auth_headers, create_home_thread, patch_inline_session_local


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
        "next_chip_set": "level_subjects",
        "ready_for_diagnostic": False,
        "declined_408": False,
    }


def _full_self_assessment_slots() -> list[dict]:
    return [
        {"section": "DS", "level": "basic", "notes": None},
        {"section": "CO", "level": "basic", "notes": None},
        {"section": "OS", "level": "basic", "notes": None},
        {"section": "CN", "level": "basic", "notes": None},
    ]


def _complete_profile() -> dict:
    return {
        "daily_minutes_weekday": 120,
        "daily_minutes_weekend": 240,
        "learning_mode": "parallel",
        "exam_year": 2026,
    }


def test_start_diagnostic_intent_is_deterministic_for_text_and_chip_id() -> None:
    raw = {
        "reply_text": "好的，开始诊断吧。",
        "target_intent": "clarify",
        "slots": [],
        "profile": {},
        "next_chip_set": "none",
        "ready_for_diagnostic": False,
        "declined_408": False,
    }

    from_text = normalize_onboarding_turn_result(
        raw,
        user_text="开始 8 题诊断",
        existing_slots=_full_self_assessment_slots(),
        existing_profile=_complete_profile(),
    )
    from_chip = normalize_onboarding_turn_result(
        raw,
        user_text="好的",
        existing_slots=_full_self_assessment_slots(),
        existing_profile=_complete_profile(),
        source_chip_id="start_diagnostic",
    )

    assert from_text.target_intent == "start_diagnostic"
    assert from_chip.target_intent == "start_diagnostic"
    assert from_text.next_chip_set == "none"
    assert from_chip.next_chip_set == "none"


def test_skip_or_diag_reply_preserves_llm_text_and_adds_explanation() -> None:
    parsed = normalize_onboarding_turn_result(
        {
            "reply_text": "我已经记下你的基础和时间安排。",
            "target_intent": "fill_profile",
            "slots": [],
            "profile": {},
            "next_chip_set": "skip_or_diag",
            "ready_for_diagnostic": False,
            "declined_408": False,
        },
        user_text="每天 120 分钟，四科并行，2026 考研",
        existing_slots=_full_self_assessment_slots(),
        existing_profile=_complete_profile(),
    )

    assert parsed.reply_text.startswith("我已经记下你的基础和时间安排。")
    assert "8 题诊断大约 3 分钟" in parsed.reply_text
    assert "好的，基础信息够了" not in parsed.reply_text
    assert ONBOARDING_CHIP_SETS["skip_or_diag"][0]["description"]


def test_skip_to_plan_intent_requires_user_skip_signal() -> None:
    parsed = normalize_onboarding_turn_result(
        {
            "reply_text": "我先确认你的考试年份。",
            "target_intent": "skip_to_plan",
            "slots": [],
            "profile": {},
            "next_chip_set": "none",
            "ready_for_diagnostic": False,
            "declined_408": False,
        },
        user_text="2026 考研",
        existing_slots=_full_self_assessment_slots(),
        existing_profile={},
    )

    assert parsed.target_intent == "fill_profile"
    assert parsed.next_chip_set == "daily_minutes"


def test_missing_exam_year_does_not_offer_skip_or_diagnostic() -> None:
    parsed = normalize_onboarding_turn_result(
        {
            "reply_text": "你准备参加哪一年的考研？",
            "target_intent": "fill_profile",
            "slots": [],
            "profile": {},
            "next_chip_set": "skip_or_diag",
            "ready_for_diagnostic": False,
            "declined_408": False,
        },
        user_text="并行模式，四科一起推进",
        existing_slots=_full_self_assessment_slots(),
        existing_profile={
            "daily_minutes_weekday": 120,
            "daily_minutes_weekend": 240,
            "learning_mode": "parallel",
        },
    )

    assert parsed.next_chip_set == "none"
    assert "8 题诊断大约 3 分钟" not in parsed.reply_text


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
                valid_to=today + timedelta(days=6),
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


def test_runtime_v2_flag_routes_home_messages_to_langgraph(app_client, monkeypatch) -> None:
    onboarding_calls = []
    orchestrator_calls = []
    runtime_v2_calls = []

    async def fake_onboarding(**kwargs):
        onboarding_calls.append(kwargs)

    async def fake_orchestrator(**kwargs):
        orchestrator_calls.append(kwargs)

    async def fake_runtime_v2(**kwargs):
        runtime_v2_calls.append(kwargs)

    monkeypatch.setattr("app.core.config.settings.agent_runtime_v2_enabled", True)
    monkeypatch.setattr("app.api.v1.threads.run_onboarding_turn", fake_onboarding)
    monkeypatch.setattr("app.api.v1.threads.run_orchestrated_turn", fake_orchestrator)
    monkeypatch.setattr("app.api.v1.threads.run_agent_runtime_v2_turn", fake_runtime_v2)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    thread = create_home_thread(app_client)

    response = app_client.post(
        f"/api/v1/threads/{thread['id']}/messages",
        json={"role": "user", "content": [{"type": "text", "text": "今天学什么"}], "idempotency_key": str(uuid4())},
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert onboarding_calls == []
    assert orchestrator_calls == []
    assert len(runtime_v2_calls) == 1


def test_background_runner_failure_finalizes_turn_and_allows_next_message(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    patch_inline_session_local(monkeypatch, SessionLocal)
    calls = []

    async def failing_onboarding(**kwargs):
        calls.append(kwargs)
        raise RuntimeError("runner exploded")

    monkeypatch.setattr("app.api.v1.threads.run_onboarding_turn", failing_onboarding)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    thread = create_home_thread(app_client)

    first_response = app_client.post(
        f"/api/v1/threads/{thread['id']}/messages",
        json={"role": "user", "content": [{"type": "text", "text": "考研 408"}], "idempotency_key": str(uuid4())},
        headers=auth_headers(),
    )

    assert first_response.status_code == 200
    thread_id = UUID(thread["id"])
    with SessionLocal() as db:
        assistant = db.scalars(
            select(Message)
            .where(Message.thread_id == thread_id, Message.role == "assistant")
            .order_by(Message.created_at.desc(), Message.id.desc())
        ).first()
        assert assistant is not None
        assert assistant.content == [{"type": "text", "text": "回复生成失败，请稍后重试。"}]
        assert assistant.meta["error"]["code"] == "background_task_failed"
        end_event = db.scalar(
            select(ThreadEvent).where(
                ThreadEvent.message_id == assistant.id,
                ThreadEvent.event_name == "message.end",
            )
        )
        assert end_event is not None
        assert end_event.payload["stop_reason"] == "background_error"

    second_response = app_client.post(
        f"/api/v1/threads/{thread['id']}/messages",
        json={"role": "user", "content": [{"type": "text", "text": "再试一次"}], "idempotency_key": str(uuid4())},
        headers=auth_headers(),
    )

    assert second_response.status_code == 200
    assert len(calls) == 2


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
            "next_chip_set": "level_subjects",
            "ready_for_diagnostic": False,
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        rows = db.scalars(select(SelfAssessment).where(SelfAssessment.user_id == 42)).all()
        diagnostic_count = db.scalar(select(func.count()).select_from(DiagnosticTest))
    assert [(row.section, row.self_level) for row in rows] == [("DS", "intermediate")]
    assert diagnostic_count == 0


def test_full_four_sections_with_profile_offers_skip_or_diagnostic(sqlite_engine, monkeypatch) -> None:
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
            "profile": {
                "daily_minutes_weekday": 240,
                "daily_minutes_weekend": 360,
                "learning_mode": "parallel",
                "exam_year": 2026,
            },
            "next_chip_set": "skip_or_diag",
            "ready_for_diagnostic": True,
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        assessment_count = db.scalar(select(func.count()).select_from(SelfAssessment))
        profile = db.get(UserProfile, 42)
        diagnostic_count = db.scalar(select(func.count()).select_from(DiagnosticTest))
        messages = db.scalars(select(Message).where(Message.role == "assistant").order_by(Message.created_at.asc())).all()
    assert assessment_count == 4
    assert profile.daily_minutes_weekday == 240
    assert profile.learning_mode == "parallel"
    assert profile.exam_year == 2026
    assert diagnostic_count == 0
    assert messages[-1].content[1]["chip_set_id"] == "onboarding_skip_or_diag"


def test_skip_to_plan_intent_emits_plan_card(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    monkeypatch.setattr("app.services.plan.orchestrator.background_tasks.submit", lambda _factory: None)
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
    assert payload["user_profile"] == {}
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


def test_self_assessment_intent_and_empty_object_slots_keep_llm_reply(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(SessionLocal, text="我要准备 2026 考研,计算机方向,考 408")

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": " 好的，我们先评估一下你的基础。你目前数据结构和计算机组成分别是什么水平？ ",
            "target_intent": "self_assessment",
            "declined_408": False,
            "slots": {},
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        assessment_count = db.scalar(select(func.count()).select_from(SelfAssessment))
    assistant = _assistant_messages(SessionLocal)[0]
    assert assistant.content[0]["text"] == "好的，我们先评估一下你的基础。你目前数据结构和计算机组成分别是什么水平？"
    assert assistant.content[1]["type"] == "chips"
    assert assistant.content[1]["chip_set_id"] == "onboarding_level_subjects"
    assert assessment_count == 0


def test_dict_slots_are_normalized_and_persisted(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(SessionLocal, text="数据结构基础薄弱,计组学过但忘得差不多")

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "收到,再补一下操作系统和计算机网络。",
            "target_intent": "self_assessment",
            "slots": {
                "DS": {"level": "basic", "notes": "链表弱"},
                "CO": "学过但忘得差不多",
            },
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        rows = db.scalars(select(SelfAssessment).where(SelfAssessment.user_id == 42).order_by(SelfAssessment.section.asc())).all()
    assert [(row.section, row.self_level, row.notes) for row in rows] == [
        ("CO", "basic", "计组学过但忘得差不多"),
        ("DS", "basic", "链表弱"),
    ]


def test_empty_slots_infer_mixed_free_text_then_ask_profile(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(
        SessionLocal,
        text="数据结构基础薄弱，计组学过但忘得差不多，操作系统有点基础，计网零基础",
    )

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "收到，基础信息够了，可以开始诊断。",
            "target_intent": "self_assessment",
            "slots": {},
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        rows = db.scalars(select(SelfAssessment).where(SelfAssessment.user_id == 42).order_by(SelfAssessment.section.asc())).all()
        diagnostic_count = db.scalar(select(func.count()).select_from(DiagnosticTest))
    chip_parts = [
        part
        for message in _assistant_messages(SessionLocal)
        for part in (message.content or [])
        if isinstance(part, dict) and part.get("type") == "chips"
    ]
    assert [(row.section, row.self_level) for row in rows] == [
        ("CN", "none"),
        ("CO", "basic"),
        ("DS", "basic"),
        ("OS", "intermediate"),
    ]
    assert diagnostic_count == 0
    assert chip_parts[0]["chip_set_id"] == "onboarding_daily_minutes"


def test_user_text_slot_levels_override_llm_slot_levels(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(
        SessionLocal,
        text="数据结构基础薄弱，计组学过但忘得差不多，操作系统有点基础，计网零基础",
    )

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "收到，基础信息够了，可以开始诊断。",
            "target_intent": "fill_sections",
            "slots": [
                {"section": "DS", "level": "basic"},
                {"section": "CO", "level": "basic"},
                {"section": "OS", "level": "basic"},
                {"section": "CN", "level": "basic"},
            ],
            "next_chip_set": "daily_minutes",
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        rows = db.scalars(select(SelfAssessment).where(SelfAssessment.user_id == 42).order_by(SelfAssessment.section.asc())).all()
    chip_parts = [
        part
        for message in _assistant_messages(SessionLocal)
        for part in (message.content or [])
        if isinstance(part, dict) and part.get("type") == "chips"
    ]
    assert [(row.section, row.self_level) for row in rows] == [
        ("CN", "none"),
        ("CO", "basic"),
        ("DS", "basic"),
        ("OS", "intermediate"),
    ]
    assert chip_parts[0]["chip_set_id"] == "onboarding_daily_minutes"


def test_full_sections_without_profile_asks_for_daily_minutes(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home", parent_thread_id=None, title=None)
        db.add(thread)
        db.flush()
        db.add_all(
            [
                SelfAssessment(
                    user_id=42,
                    exam_code=SELF_ASSESSMENT_EXAM_CODE,
                    section="DS",
                    self_level="none",
                    notes="数据结构零基础",
                ),
                SelfAssessment(
                    user_id=42,
                    exam_code=SELF_ASSESSMENT_EXAM_CODE,
                    section="CO",
                    self_level="none",
                    notes="计组零基础",
                ),
            ]
        )
        user_message = Message(
            thread_id=thread.id,
            user_id=42,
            role="user",
            content=[{"type": "text", "text": "操作系统和计算机网络比较熟悉"}],
            meta={},
        )
        db.add(user_message)
        db.commit()
        thread_id = thread.id
        message_id = user_message.id

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "好的，那操作系统和计网大概是什么水平？",
            "target_intent": "fill_sections",
            "slots": [],
            "next_chip_set": "daily_minutes",
            "ready_for_diagnostic": False,
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    assistant_messages = _assistant_messages(SessionLocal)
    prompt_message = next(
        message
        for message in assistant_messages
        if any(isinstance(part, dict) and part.get("type") == "chips" for part in (message.content or []))
    )
    diagnostic_messages = [
        message
        for message in assistant_messages
        if any(isinstance(part, dict) and part.get("card_type") == "diagnostic_test" for part in (message.content or []))
    ]

    assert prompt_message.content[0]["text"] == "好的，那操作系统和计网大概是什么水平？"
    assert prompt_message.content[1]["chip_set_id"] == "onboarding_daily_minutes"
    assert diagnostic_messages == []


def test_target_confirmation_returns_empty_slots_leaves_db_untouched(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(SessionLocal, text="考研 408")

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "好的,那就按 408 走。先说说数据结构和计算机组成的基础?",
            "target_intent": "fill_profile",
            "slots": [],
            "next_chip_set": "level_subjects",
            "ready_for_diagnostic": False,
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        assessment_count = db.scalar(select(func.count()).select_from(SelfAssessment))
    assert assessment_count == 0


def test_profile_slots_are_inferred_and_persisted(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(
        SessionLocal,
        text="我准备 2027 考研，全职备考，顺序模式先主攻数据结构",
    )

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "收到，再补一下四科基础水平。",
            "target_intent": "fill_profile",
            "slots": [],
            "profile": {},
            "next_chip_set": "level_subjects",
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        profile = db.get(UserProfile, 42)

    assert profile.daily_minutes_weekday == 240
    assert profile.daily_minutes_weekend == 360
    assert profile.learning_mode == "sequential"
    assert profile.primary_subject == "DS"
    assert profile.exam_year == 2027


def test_refusal_uses_default_minutes_and_mode_without_default_exam_year(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_onboarding_session(monkeypatch, SessionLocal)
    thread_id, message_id = _seed_home_user_message(SessionLocal, text="时长和模式你定，都行")

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply_text": "好，我先按默认节奏排，再聊各科基础。",
            "target_intent": "fill_profile",
            "slots": [],
            "profile": {},
            "next_chip_set": "level_subjects",
            "declined_408": False,
        }

    monkeypatch.setattr(deepseek, "chat_completion_json", fake_chat_completion_json)

    asyncio.run(run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id))

    with SessionLocal() as db:
        profile = db.get(UserProfile, 42)

    assert profile.daily_minutes_weekday == 240
    assert profile.daily_minutes_weekend == 360
    assert profile.learning_mode == "sequential"
    assert profile.primary_subject == "DS"
    assert profile.exam_year is None
