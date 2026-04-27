from __future__ import annotations

import os
from datetime import date, timedelta
from importlib import import_module
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.core.config import AGENT_DEFAULT_TASK, llm_task_config, settings
from app.models import DailyRetrospective, Message, PlanAdjustmentCandidate, StudyPlan, Thread, UserProfile
from app.orchestrator.graph import build_agent_graph
from app.orchestrator.nodes.conversation import converse_with_llm
from app.orchestrator.nodes.router import RouterDecision, route_with_llm
from app.services import deepseek
from app.services.concept_service import generate_concept_explanation_via_llm
from app.services.home_context_service import build_home_context_snapshot
from app.services.onboarding import run_onboarding_turn
from app.services.onboarding.extraction import call_extraction_llm
from app.services.onboarding.reply import call_reply_llm
from app.services.onboarding.rules import StateTransition
from app.services.onboarding.stage import OnboardingStage
from app.services.onboarding.state import OnboardingState, load_state
from app.services.plan.candidates import LOW_PRACTICE_SCORE_SOURCE, upsert_review_task_candidate
from app.services.plan.llm import GeneratedPlan, _request_plan_tool
from app.services.retrospective_service import (
    RetrospectiveSummaryPayload,
    _build_summary_messages,
    _generate_next_day_tasks,
)
from app.services.syllabus_service import valid_point_ids


pytestmark = pytest.mark.live_llm

LIVE_LLM_TIMEOUT_SECONDS = 20


class _NoImmersionState:
    def get_immersion_lock(self, _user_id: int):
        return None


def _require_live_llm() -> None:
    if os.environ.get("RUN_LIVE_LLM") != "1":
        pytest.skip("set RUN_LIVE_LLM=1 to run live LLM smoke tests")
    if not llm_task_config(AGENT_DEFAULT_TASK).api_key.strip():
        pytest.skip("LLM_AGENT_DEFAULT_API_KEY is required for live LLM smoke tests")


def _patch_graph_runtime(monkeypatch, SessionLocal) -> None:
    persist_module = import_module("app.orchestrator.nodes.persist")
    concept_enricher_module = import_module("app.orchestrator.nodes.concept_enricher")
    immersion_module = import_module("app.orchestrator.nodes.immersion")
    monkeypatch.setattr(persist_module, "SessionLocal", SessionLocal)
    monkeypatch.setattr(concept_enricher_module.persist_module, "SessionLocal", SessionLocal)
    monkeypatch.setattr(immersion_module, "get_session_state", lambda: _NoImmersionState())


def _create_home_thread(SessionLocal) -> str:
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home")
        db.add(thread)
        db.commit()
        return str(thread.id)


def _assistant_messages(SessionLocal, *, thread_id: str) -> list[Message]:
    with SessionLocal() as db:
        return db.scalars(
            select(Message)
            .where(Message.thread_id == UUID(str(thread_id)), Message.role == "assistant")
            .order_by(Message.created_at.asc(), Message.id.asc())
        ).all()


def _assistant_text_messages(SessionLocal, *, thread_id: str) -> list[str]:
    texts: list[str] = []
    for message in _assistant_messages(SessionLocal, thread_id=thread_id):
        joined = "".join(
            str(part.get("text") or "")
            for part in message.content or []
            if isinstance(part, dict) and part.get("type") == "text"
        ).strip()
        if joined:
            texts.append(joined)
    return texts


def _assistant_content_strings(SessionLocal, *, thread_id: str) -> list[str]:
    strings: list[str] = []
    for message in _assistant_messages(SessionLocal, thread_id=thread_id):
        for part in message.content or []:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "text":
                strings.append(str(part.get("text") or ""))
                continue
            if part.get("type") == "card":
                payload = part.get("payload") if isinstance(part.get("payload"), dict) else {}
                strings.extend(
                    str(payload.get(key) or "")
                    for key in ("title", "point_name", "subject", "explanation_md")
                )
    return [item for item in strings if item.strip()]


def _cards(SessionLocal, *, thread_id: str, card_type: str | None = None) -> list[dict]:
    cards: list[dict] = []
    for message in _assistant_messages(SessionLocal, thread_id=thread_id):
        for part in message.content or []:
            if not isinstance(part, dict) or part.get("type") != "card":
                continue
            if card_type is not None and part.get("card_type") != card_type:
                continue
            cards.append(part)
    return cards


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


@pytest.mark.asyncio
async def test_live_router_tool_smoke(monkeypatch) -> None:
    _require_live_llm()
    monkeypatch.setattr(settings, "llm_plan_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)

    decision = await route_with_llm(
        {
            "user_id": 42,
            "thread_id": "live-router-smoke",
            "input_text": "今天不想写题",
            "event": {},
            "current_card": {},
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert isinstance(decision, RouterDecision)
    assert decision.route_kind == "chat"


@pytest.mark.asyncio
async def test_live_graph_chat_persist_smoke(sqlite_engine, monkeypatch) -> None:
    _require_live_llm()
    _, SessionLocal = sqlite_engine
    _patch_graph_runtime(monkeypatch, SessionLocal)
    monkeypatch.setattr(settings, "llm_plan_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home")
        db.add(thread)
        db.commit()
        thread_id = str(thread.id)

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "今天不想写题",
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    with SessionLocal() as db:
        messages = db.scalars(select(Message).where(Message.thread_id == thread.id)).all()
    text_parts = [
        str(part.get("text") or "")
        for message in messages
        for part in message.content or []
        if isinstance(part, dict) and part.get("type") == "text"
    ]
    assert result["route_kind"] == "push_chat_message"
    assert result["persisted_events"][-1]["event_name"] == "message.end"
    assert any(text.strip() for text in text_parts)


@pytest.mark.asyncio
async def test_live_conversation_tool_smoke(monkeypatch) -> None:
    _require_live_llm()
    monkeypatch.setattr(settings, "llm_plan_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)

    update = await converse_with_llm(
        {
            "user_id": 42,
            "thread_id": "live-conversation-smoke",
            "route_kind": "chat",
            "input_text": "今天不想写题",
            "event": {},
            "current_card": {},
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert update["route_kind"] == "push_chat_message"
    assert update["conversation_tool"] == "push_chat_message"
    assert 1 <= len(update["chat_message"].strip()) <= 1600


@pytest.mark.asyncio
async def test_live_plan_generation_tool_smoke(monkeypatch) -> None:
    _require_live_llm()
    monkeypatch.setattr(settings, "llm_plan_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)
    valid_catalog = {
        "DS": "ds.linear.array",
        "CO": "co.number.representation",
        "OS": "os.process.state",
        "CN": "cn.arch.layering",
    }
    raw = await _request_plan_tool(
        [
            {
                "role": "system",
                "content": (
                    "你是 408 学习计划生成器。必须调用 submit_plan，生成 5 个任务，"
                    "日期使用 2026-04-27 到 2026-05-03 之间，任务覆盖 DS/CO/OS/CN。"
                    "非 mock_exam 任务的 point_ids 只能从用户给出的可用 point_id 中选择。"
                ),
            },
            {
                "role": "user",
                "content": (
                    "用户每天 60 分钟，数据结构和操作系统较弱。"
                    f"可用 point_id: {valid_catalog}。请生成一版可执行的 408 周计划。"
                ),
            },
        ],
        max_retries=0,
    )
    parsed = GeneratedPlan.model_validate(raw)
    allowed_point_ids = valid_point_ids()
    returned_point_ids = [
        point_id
        for task in parsed.tasks
        if task.task_type != "mock_exam"
        for point_id in task.point_ids
    ]
    unknown_point_ids = [point_id for point_id in returned_point_ids if point_id not in allowed_point_ids]

    assert parsed.rationale.strip()
    assert len(parsed.tasks) >= 5
    assert {task.section for task in parsed.tasks} <= {"DS", "CO", "OS", "CN"}
    assert returned_point_ids
    assert unknown_point_ids == []


@pytest.mark.asyncio
async def test_live_retrospective_json_smoke() -> None:
    _require_live_llm()
    row = DailyRetrospective(
        user_id=42,
        local_date=date(2026, 4, 22),
        status="pending",
        total_minutes=45,
        activity_count=2,
        plan_completion_rate=0.5,
        evidence_json={
            "practice": {"session_count": 1, "correct": 5, "total": 10, "duration_ms": 1800000},
            "review": {"session_count": 0, "correct": 0, "total": 0, "mastered_added": 0, "duration_ms": 0},
            "concept_explained": {"turn_count": 1, "duration_ms": 900000},
            "diagnostic": {"completed": False, "count": 0},
            "self_assessment": {"submitted": False, "count": 0},
            "plan_adoption": {"count": 0},
        },
        alignment_breakdown_json={"aligned_pct": 0.8, "ad_hoc_pct": 0.2, "deviation_point_ids": []},
        mastery_delta_json={"top_improved": [], "top_dropped": []},
        wrong_book_delta_json={"added_count": 5, "point_ids": ["408-DS-PHASE2H"]},
        streak_snapshot_json={"current_streak_days": 2, "longest_streak_days": 3},
        plan_tasks_snapshot_json=[
            {"title": "线性表 10 题练习", "task_type": "practice", "status": "done"},
            {"title": "操作系统复习", "task_type": "review", "status": "pending"},
        ],
        user_reflection_text="今天练习正确率一般，明天想先复盘错题。",
    )

    raw = await deepseek.request_json_completion(
        messages=_build_summary_messages(row),
        timeout_seconds=LIVE_LLM_TIMEOUT_SECONDS,
        temperature=0.2,
        max_retries=0,
    )
    parsed = RetrospectiveSummaryPayload.model_validate(raw)

    assert str(parsed.affirmation or "").strip()
    assert str(parsed.issue or "").strip()
    assert str(parsed.suggestion or "").strip()
    assert len(parsed.next_day_suggestions) <= 3


@pytest.mark.asyncio
async def test_live_next_day_plan_json_smoke(monkeypatch) -> None:
    _require_live_llm()
    monkeypatch.setattr(settings, "retrospective_llm_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)

    tasks = await _generate_next_day_tasks(
        {
            "target_date": "2026-04-23",
            "rolled_tasks": [
                {
                    "title": "操作系统复习",
                    "section": "OS",
                    "task_type": "review",
                    "point_ids": ["os.process.state"],
                    "estimated_minutes": 30,
                }
            ],
            "new_wrong_book_point_ids": ["ds.linear.array"],
            "weakest_point_ids": ["os.process.state"],
            "policy_focus": {
                "source": "retrospective_signals",
                "focus_point_ids": ["ds.linear.array", "os.process.state"],
            },
            "plan_adjustment_candidates": [],
            "plan_adjustment_governance": {
                "visible_count": 0,
                "hidden_child_count": 0,
                "review_group_count": 0,
            },
            "user_reflection_text": "今天线性表错题比较多，明天想先复盘。",
            "exam_days_remaining": 240,
        }
    )

    assert 3 <= len(tasks) <= 8
    assert {task.task_type for task in tasks} <= {"practice", "review"}
    assert all(task.title.strip() for task in tasks)


def test_live_concept_explanation_json_smoke(monkeypatch) -> None:
    _require_live_llm()
    monkeypatch.setattr(settings, "concept_explanation_llm_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)

    explanation_md = generate_concept_explanation_via_llm(
        point={
            "point_id": "ds.linear.array",
            "name": "数组与顺序表",
            "subject": "DS",
            "chapter": "线性表",
        }
    )

    assert len(explanation_md.strip()) >= 40
    assert "数组" in explanation_md or "顺序表" in explanation_md


@pytest.mark.asyncio
async def test_live_onboarding_extraction_and_reply_smoke(monkeypatch) -> None:
    _require_live_llm()
    monkeypatch.setattr(settings, "onboarding_dialog_llm_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)
    state = OnboardingState(current_stage=OnboardingStage.COLLECT_SECTIONS)
    user_text = "我 2027 考研，数据结构一般，操作系统比较弱，工作日每天两小时，周末三小时。"
    time_context = {"today": "2026-04-27", "timezone": "Asia/Shanghai"}

    extraction = await call_extraction_llm(state, user_text, time_context=time_context)
    transition = StateTransition(
        committed={
            "sections": {"DS": "basic", "OS": "none"},
            "profile": {
                "daily_minutes_weekday": 120,
                "daily_minutes_weekend": 180,
                "exam_year": 2027,
            },
        },
        next_stage=OnboardingStage.COLLECT_MODE,
        intent=extraction.intent,
    )
    reply = await call_reply_llm(state, transition, user_text, time_context=time_context)

    assert extraction.intent
    assert extraction.fields
    assert reply.strip()
    assert len(reply) <= 800
    assert "皮毛" not in reply
    assert "完全没碰过" not in reply


@pytest.mark.asyncio
async def test_live_streaming_smoke() -> None:
    _require_live_llm()
    chunks = []
    async for chunk in deepseek.stream_chat_completion(
        messages=[
            {"role": "system", "content": "你是 408 学习助手。只用一句中文回答。"},
            {"role": "user", "content": "用一句话鼓励我复习操作系统。"},
        ],
        timeout_seconds=LIVE_LLM_TIMEOUT_SECONDS,
        idle_timeout_seconds=LIVE_LLM_TIMEOUT_SECONDS,
    ):
        if chunk.text_delta:
            chunks.append(chunk.text_delta)

    assert "".join(chunks).strip()


def test_live_graph_multi_turn_chat_carries_history(sqlite_engine, monkeypatch) -> None:
    _require_live_llm()
    _, SessionLocal = sqlite_engine
    _patch_graph_runtime(monkeypatch, SessionLocal)
    monkeypatch.setattr(settings, "llm_plan_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)
    thread_id = _create_home_thread(SessionLocal)
    graph = build_agent_graph()

    turn1 = graph.invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "今天状态不太好，不想做难题",
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )
    conversation_history = [{"role": "user", "content": "今天状态不太好，不想做难题"}]
    if str(turn1.get("chat_message") or "").strip():
        conversation_history.append({"role": "assistant", "content": turn1["chat_message"]})

    result = graph.invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "那就复习错题吧",
            "conversation_history": conversation_history,
            "user_context": {
                "user_profile": {"coach_persona": "balanced"},
                "wrong_book": {
                    "due_today_count": 2,
                    "total_open_count": 5,
                    "recent_added_count": 1,
                },
            },
        }
    )

    assistant_messages = _assistant_messages(SessionLocal, thread_id=thread_id)
    wrong_book_cards = _cards(SessionLocal, thread_id=thread_id, card_type="wrong_book_card")
    active_wrong_book_cards = [card for card in wrong_book_cards if card.get("state") == "active"]

    assert result["route_kind"] == "generate_card"
    assert len(assistant_messages) >= 2
    assert active_wrong_book_cards
    assert active_wrong_book_cards[-1]["payload"] == {
        "due_today_count": 2,
        "total_open_count": 5,
        "recent_added_count": 1,
    }
    assert all(_assistant_text_messages(SessionLocal, thread_id=thread_id))


@pytest.mark.asyncio
async def test_live_onboarding_full_fsm_walks_to_terminal(sqlite_engine, monkeypatch) -> None:
    _require_live_llm()
    _, SessionLocal = sqlite_engine
    _patch_graph_runtime(monkeypatch, SessionLocal)
    monkeypatch.setattr(settings, "onboarding_dialog_llm_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)

    runner_module = import_module("app.services.onboarding.runner")
    monkeypatch.setattr(runner_module, "SessionLocal", SessionLocal)
    monkeypatch.setattr(
        runner_module,
        "ensure_skip_to_plan_card",
        lambda _db, *, user_id: ({}, str(uuid4()), str(uuid4())),
    )
    monkeypatch.setattr(runner_module, "submit_plan_generation", lambda **_kwargs: None)
    monkeypatch.setattr(runner_module, "emit_exam_year_changed_hook", lambda *_args, **_kwargs: None)

    initial_state = OnboardingState(current_stage=OnboardingStage.COLLECT_SECTIONS)
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home")
        db.add(thread)
        db.add(
            UserProfile(
                user_id=42,
                onboarding_status="in_progress",
                onboarding_meta={
                    "auto_filled_fields": list(initial_state.auto_filled_fields),
                    "pending_propose": initial_state.pending_propose,
                    "recently_rejected_fields": list(initial_state.recently_rejected_fields),
                },
            )
        )
        db.commit()
        thread_id = thread.id

    terminal_stages = {
        OnboardingStage.DONE_DIAGNOSTIC,
        OnboardingStage.DONE_PLAN,
        OnboardingStage.READY,
    }
    inputs = [
        "我2027考研，数据结构和操作系统比较弱，计组中等，计网零基础",
        "工作日每天90分钟，周末3小时",
        "希望先做诊断",
        "2027年考",
    ]
    turns_taken = 0
    final_state = initial_state
    for user_text in inputs[:6]:
        turns_taken += 1
        with SessionLocal() as db:
            user_message = Message(
                thread_id=thread_id,
                user_id=42,
                role="user",
                content=[{"type": "text", "text": user_text}],
            )
            db.add(user_message)
            db.commit()
            user_message_id = user_message.id

        await run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=user_message_id)

        with SessionLocal() as db:
            final_state = load_state(db, user_id=42)
        if final_state.current_stage in terminal_stages:
            break

    committed = final_state.to_summary_dict()
    assistant_texts = _assistant_text_messages(SessionLocal, thread_id=str(thread_id))

    assert turns_taken <= 6
    assert final_state.current_stage in terminal_stages
    assert committed["sections"]
    assert final_state.daily_minutes_weekday is not None
    assert final_state.daily_minutes_weekday > 0
    assert len(assistant_texts) >= turns_taken
    assert all(text.strip() for text in assistant_texts)
    assert all(len(text) <= 800 for text in assistant_texts)


def test_live_graph_plan_adjustment_dialog_smoke(sqlite_engine, monkeypatch) -> None:
    _require_live_llm()
    _, SessionLocal = sqlite_engine
    _patch_graph_runtime(monkeypatch, SessionLocal)
    monkeypatch.setattr(settings, "llm_plan_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)
    thread_id = _create_home_thread(SessionLocal)
    _seed_active_plan_with_review_candidate(SessionLocal)

    with SessionLocal() as db:
        candidates = db.scalars(
            select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.user_id == 42)
        ).all()
        user_context = build_home_context_snapshot(db, user_id=42)
    assert candidates
    assert int(user_context["plan_adjustment"]["visible_count"]) > 0
    user_context["user_profile"]["coach_persona"] = "balanced"

    result = build_agent_graph().invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "明天怎么安排",
            "user_context": user_context,
        }
    )

    assistant_messages = _assistant_messages(SessionLocal, thread_id=thread_id)
    persisted_text = "\n".join(_assistant_text_messages(SessionLocal, thread_id=thread_id))

    assert result["route_kind"] == "push_chat_message"
    assert len(assistant_messages) == 1
    assert any(marker in persisted_text for marker in {"数组", "DS"})


def test_live_concept_followup_two_turns(sqlite_engine, monkeypatch) -> None:
    _require_live_llm()
    _, SessionLocal = sqlite_engine
    _patch_graph_runtime(monkeypatch, SessionLocal)
    monkeypatch.setattr(settings, "llm_plan_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)
    monkeypatch.setattr(settings, "concept_explanation_llm_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)
    thread_id = _create_home_thread(SessionLocal)
    graph = build_agent_graph()

    graph.invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "讲一下数组与顺序表",
            "user_context": {"current_plan": {"point_ids": ["ds.linear.array"]}},
        }
    )
    conversation_history = [{"role": "user", "content": "讲一下数组与顺序表"}]
    turn1_content = " ".join(_assistant_content_strings(SessionLocal, thread_id=thread_id))
    if turn1_content.strip():
        conversation_history.append({"role": "assistant", "content": turn1_content[:1000]})

    graph.invoke(
        {
            "user_id": 42,
            "thread_id": thread_id,
            "input_text": "再讲讲随机访问",
            "conversation_history": conversation_history,
            "user_context": {"current_plan": {"point_ids": ["ds.linear.array"]}},
        }
    )

    assistant_messages = _assistant_messages(SessionLocal, thread_id=thread_id)
    all_assistant_content = "\n".join(_assistant_content_strings(SessionLocal, thread_id=thread_id))
    concept_cards = _cards(SessionLocal, thread_id=thread_id, card_type="concept_explanation_card")
    concept_payloads = [
        card.get("payload") for card in concept_cards if isinstance(card.get("payload"), dict)
    ]
    matching_payloads = [
        payload for payload in concept_payloads if payload.get("point_id") == "ds.linear.array"
    ]

    assert len(assistant_messages) >= 2
    assert matching_payloads
    assert matching_payloads[-1]["subject"] == "DS"
    assert len(str(matching_payloads[-1]["explanation_md"]).strip()) >= 40
    assert any(marker in all_assistant_content for marker in {"数组", "顺序表", "随机访问"})
