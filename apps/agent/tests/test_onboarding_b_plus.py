from __future__ import annotations

import json
from uuid import UUID

import pytest
from sqlalchemy import select

from app.cards.self_assessment import SELF_ASSESSMENT_EXAM_CODE
from app.models import Message, SelfAssessment, Thread, UserProfile
from app.services import deepseek
from app.services.onboarding.runner import run_onboarding_turn


@pytest.mark.asyncio
async def test_implied_good_undergrad_grades_create_section_pending_only(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="我各科本科成绩都不错",
        master_reply="本科成绩不错是个好信号，不过我先确认一下：四门都算学过有印象吗？",
        candidate_slots=_section_slots("我各科本科成绩都不错", policy="confirm_first"),
    )

    with SessionLocal() as db:
        assert _assessments(db) == {}
        profile = db.get(UserProfile, 42)
        assert profile is not None
        assert profile.daily_minutes_weekday is None
        assert profile.exam_year is None
        pending = profile.onboarding_meta["pending_proposals"]
        assert set(pending) == {"sections.DS", "sections.CO", "sections.OS", "sections.CN"}
        assert {item["value"] for item in pending.values()} == {"intermediate"}
        beliefs = profile.onboarding_meta["profile_beliefs"]
        assert beliefs["sections.DS"]["source"] == "user_implied"
        assert beliefs["sections.DS"]["usable_for_plan"] is False


@pytest.mark.asyncio
async def test_default_request_in_sections_context_never_defaults_sections(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="你帮我定吧",
        master_reply="四科基础不能我替你拍脑袋定。你可以简单说：没学过、有一点、学过有印象、比较熟。",
        candidate_slots=_section_slots("你帮我定吧", value="none", policy="default_allowed"),
    )

    with SessionLocal() as db:
        assert _assessments(db) == {}
        profile = db.get(UserProfile, 42)
        assert profile is not None
        assert profile.onboarding_meta["pending_proposals"] == {}
        assistant_text = _last_assistant_text(db, thread_id)
        assert "不能我替你" in assistant_text


@pytest.mark.asyncio
async def test_master_fallback_does_not_leak_gap_hint_when_llm_key_missing(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)

    await _run_turn_with_completion(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="先聊聊我的情况",
        fake_tool_completion=_make_fake_tool_completion(
            scripted_slots=None,
            master_raises=True,
        ),
    )

    with SessionLocal() as db:
        assistant_text = _last_assistant_text(db, thread_id)
        assert "用户还没有" not in assistant_text
        assert "gap_hint" not in assistant_text
        assert "四科基础" in assistant_text


@pytest.mark.asyncio
async def test_all_weak_sections_commit_with_deterministic_fallback(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)

    await _run_turn_with_completion(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="我是跨考生，这四门科目都挺弱的",
        fake_tool_completion=_make_fake_tool_completion(
            scripted_slots=None,
            master_raises=True,
            harvest_raises=True,
        ),
    )

    with SessionLocal() as db:
        assert _assessments(db) == {
            "DS": "basic",
            "CO": "basic",
            "OS": "basic",
            "CN": "basic",
        }
        assistant_text = _last_assistant_text(db, thread_id)
        assert "用户还没有" not in assistant_text
        assert "哪一年" in assistant_text


@pytest.mark.asyncio
async def test_all_zero_sections_commit_with_deterministic_fallback(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)

    await _run_turn_with_completion(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="四科都零基础",
        fake_tool_completion=_make_fake_tool_completion(
            scripted_slots=None,
            master_raises=True,
            harvest_raises=True,
        ),
    )

    with SessionLocal() as db:
        assert _assessments(db) == {
            "DS": "none",
            "CO": "none",
            "OS": "none",
            "CN": "none",
        }


@pytest.mark.asyncio
async def test_default_request_in_time_context_writes_time_defaults(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)
    _seed_sections(SessionLocal)

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="你帮我定吧",
        master_reply="那时间我先按工作日 2 小时、周末 3 小时起步，后面想改直接说。",
        candidate_slots=[
            _slot("daily_minutes_weekday", 120, "你帮我定吧", "default_allowed"),
            _slot("daily_minutes_weekend", 180, "你帮我定吧", "default_allowed"),
        ],
    )

    with SessionLocal() as db:
        profile = db.get(UserProfile, 42)
        assert profile.daily_minutes_weekday == 120
        assert profile.daily_minutes_weekend == 180
        beliefs = profile.onboarding_meta["profile_beliefs"]
        assert beliefs["daily_minutes_weekday"]["source"] == "system_default"
        assert beliefs["daily_minutes_weekday"]["usable_for_plan"] is True


@pytest.mark.asyncio
async def test_exam_year_can_be_committed_cross_stage(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)
    user_text = "先聊年份吧，我准备2027年考"

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text=user_text,
        master_reply="可以，年份先记住。四科基础我们后面再自然补一下。",
        candidate_slots=[_slot("exam_year", 2027, "我准备2027年考", "commit_now", evidence_span="2027")],
    )

    with SessionLocal() as db:
        profile = db.get(UserProfile, 42)
        assert profile.exam_year == 2027
        assert _assessments(db) == {}


@pytest.mark.asyncio
async def test_mixed_exam_year_commit_and_sections_pending(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)
    user_text = "我各科本科成绩都不错。我准备2027年考"

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text=user_text,
        master_reply="2027 年先记下。四科都按学过有印象理解对吗？",
        candidate_slots=[
            *_section_slots("我各科本科成绩都不错", policy="confirm_first"),
            _slot("exam_year", 2027, "我准备2027年考", "commit_now", evidence_span="2027"),
        ],
    )

    with SessionLocal() as db:
        profile = db.get(UserProfile, 42)
        assert profile.exam_year == 2027
        assert _assessments(db) == {}
        assert set(profile.onboarding_meta["pending_proposals"]) == {
            "sections.DS",
            "sections.CO",
            "sections.OS",
            "sections.CN",
        }


@pytest.mark.asyncio
async def test_explicit_weekday_weekend_time_commits_directly(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)
    user_text = "工作日2小时周末4小时"

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text=user_text,
        master_reply="好，工作日 2 小时、周末 4 小时记下。",
        candidate_slots=[
            _slot("daily_minutes_weekday", 120, "工作日2小时", "commit_now"),
            _slot("daily_minutes_weekend", 240, "周末4小时", "commit_now"),
        ],
    )

    with SessionLocal() as db:
        profile = db.get(UserProfile, 42)
        assert profile.daily_minutes_weekday == 120
        assert profile.daily_minutes_weekend == 240


@pytest.mark.asyncio
async def test_commit_now_accepts_quoted_evidence_from_latest_user(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)
    user_text = "目标是 2027 年，工作日每天 3 小时，周末每天 6 小时。"

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text=user_text,
        master_reply="好，年份和时间我先记下。",
        candidate_slots=[
            _slot("exam_year", 2027, "用户明确说‘目标是 2027 年’", "commit_now", evidence_span="2027"),
            _slot(
                "daily_minutes_weekday",
                180,
                "用户说‘工作日每天 3 小时’",
                "commit_now",
                evidence_span="工作日每天 3 小时",
            ),
            _slot(
                "daily_minutes_weekend",
                360,
                "用户说‘周末每天 6 小时’",
                "commit_now",
                evidence_span="周末每天 6 小时",
            ),
            _slot(
                "learning_mode",
                "parallel",
                "用户明确说‘并行’",
                "commit_now",
                evidence_span="用户说2030年",
            ),
        ],
    )

    with SessionLocal() as db:
        profile = db.get(UserProfile, 42)
        assert profile.exam_year == 2027
        assert profile.daily_minutes_weekday == 180
        assert profile.daily_minutes_weekend == 360
        assert profile.learning_mode is None
        beliefs = profile.onboarding_meta["profile_beliefs"]
        assert beliefs["exam_year"]["source"] == "user_explicit"
        assert "learning_mode" not in beliefs


@pytest.mark.asyncio
async def test_pending_consumed_by_confirmation(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="我各科本科成绩都不错",
        master_reply="四门都按学过有印象理解对吗？",
        candidate_slots=_section_slots("我各科本科成绩都不错", policy="confirm_first"),
    )
    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="对",
        master_reply="好，那四科基础先这样记。",
        candidate_slots=[],
    )

    with SessionLocal() as db:
        assert _assessments(db) == {
            "DS": "intermediate",
            "CO": "intermediate",
            "OS": "intermediate",
            "CN": "intermediate",
        }
        profile = db.get(UserProfile, 42)
        assert profile.onboarding_meta["pending_proposals"] == {}
        beliefs = profile.onboarding_meta["profile_beliefs"]
        assert beliefs["sections.DS"]["source"] == "user_implied_confirmed"
        assert beliefs["sections.DS"]["evidence_span"] == "对"


@pytest.mark.asyncio
async def test_pending_denied_and_contradicted_uses_new_values(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="我各科本科成绩都不错",
        master_reply="四门都按学过有印象理解对吗？",
        candidate_slots=_section_slots("我各科本科成绩都不错", policy="confirm_first"),
    )
    correction = "不对，DS 零基础，CO 基础薄，OS 学过，CN 学过"
    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text=correction,
        master_reply="明白，按你这版来。",
        candidate_slots=[
            _slot("sections.DS", "none", correction, "commit_now"),
            _slot("sections.CO", "basic", correction, "commit_now"),
            _slot("sections.OS", "intermediate", correction, "commit_now"),
            _slot("sections.CN", "intermediate", correction, "commit_now"),
        ],
    )

    with SessionLocal() as db:
        assert _assessments(db) == {
            "DS": "none",
            "CO": "basic",
            "OS": "intermediate",
            "CN": "intermediate",
        }
        profile = db.get(UserProfile, 42)
        assert profile.onboarding_meta["pending_proposals"] == {}
        beliefs = profile.onboarding_meta["profile_beliefs"]
        assert beliefs["sections.DS"]["source"] == "user_explicit"


@pytest.mark.asyncio
async def test_pending_expires_after_two_turns_without_confirmation(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = _create_thread(SessionLocal)

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="我各科本科成绩都不错",
        master_reply="四门都按学过有印象理解对吗？",
        candidate_slots=_section_slots("我各科本科成绩都不错", policy="confirm_first"),
    )
    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="我再想想",
        master_reply="没关系，可以想清楚再说。",
        candidate_slots=[],
    )
    with SessionLocal() as db:
        pending = db.get(UserProfile, 42).onboarding_meta["pending_proposals"]
        assert {item["turns_remaining"] for item in pending.values()} == {1}

    await _run_scripted_turn(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text="先聊时间吧",
        master_reply="可以，那先说工作日和周末每天大概能学多久。",
        candidate_slots=[],
    )

    with SessionLocal() as db:
        # 第三轮 streak=2 触发 generate_assumption_plan，guard 注入兜底
        # 默认值；pending pool 仍按 TTL 已经清空。
        assert _assessments(db) == {"DS": "basic", "CO": "basic", "OS": "basic", "CN": "basic"}
        profile = db.get(UserProfile, 42)
        assert profile.onboarding_meta["pending_proposals"] == {}


async def _run_scripted_turn(
    SessionLocal,
    monkeypatch,
    *,
    thread_id: UUID,
    text: str,
    master_reply: str,
    candidate_slots: list[dict],
    master_action: str = "answer_only",
    master_focus_topic: str | None = None,
    master_target_field: str | None = None,
    master_user_intent: str = "give_info",
) -> None:
    await _run_turn_with_completion(
        SessionLocal,
        monkeypatch,
        thread_id=thread_id,
        text=text,
        fake_tool_completion=_make_fake_tool_completion(
            scripted_slots=candidate_slots,
            master_action=master_action,
            master_reply=master_reply,
            master_focus_topic=master_focus_topic,
            master_target_field=master_target_field,
            master_user_intent=master_user_intent,
        ),
    )


async def _run_turn_with_completion(
    SessionLocal,
    monkeypatch,
    *,
    thread_id: UUID,
    text: str,
    fake_tool_completion,
) -> None:
    monkeypatch.setattr("app.services.onboarding.runner.SessionLocal", SessionLocal)
    monkeypatch.setattr("app.services.deepseek.request_tool_completion", fake_tool_completion)

    with SessionLocal() as db:
        message = Message(
            thread_id=thread_id,
            user_id=42,
            role="user",
            content=[{"type": "text", "text": text}],
        )
        db.add(message)
        db.commit()
        message_id = message.id

    await run_onboarding_turn(thread_id=thread_id, user_id=42, user_message_id=message_id)


def _make_fake_tool_completion(
    *,
    scripted_slots: list[dict] | None,
    master_action: str = "answer_only",
    master_reply: str = "明白。",
    master_focus_topic: str | None = None,
    master_target_field: str | None = None,
    master_user_intent: str = "casual",
    master_raises: bool = False,
    harvest_raises: bool = False,
):
    from app.services.deepseek import ToolCall

    async def _fake(*, messages, tools, **_kwargs):
        tool_name = ""
        if tools and isinstance(tools, list):
            tool_name = tools[0].get("function", {}).get("name") or ""

        if tool_name == "decide_and_reply":
            if master_raises:
                raise deepseek.DeepSeekError("missing_api_key", "LLM_AGENT_DEFAULT_API_KEY 为空")
            args: dict = {
                "next_action": master_action,
                "reply_text": master_reply,
                "user_intent": master_user_intent,
            }
            if master_focus_topic:
                args["focus_topic"] = master_focus_topic
            if master_target_field:
                args["target_field"] = master_target_field
            return ToolCall(name="decide_and_reply", arguments=args)

        # default: harvest
        if harvest_raises:
            raise deepseek.DeepSeekError("missing_api_key", "LLM_AGENT_DEFAULT_API_KEY 为空")
        if scripted_slots is None:
            return ToolCall(
                name="record_onboarding_signals",
                arguments={"section_levels": [], "profile_facts": []},
            )
        section_levels: list[dict] = []
        profile_facts: list[dict] = []
        for slot in scripted_slots:
            field_name = str(slot.get("field") or "")
            shared = {
                "evidence_span": slot.get("evidence_span") or slot.get("evidence") or "",
                "commit_policy": slot.get("commit_policy") or "do_not_commit",
                "confidence": slot.get("confidence") or "medium",
            }
            if field_name.startswith("sections."):
                section_levels.append({
                    "section": field_name.split(".", 1)[1],
                    "level": slot.get("value"),
                    **shared,
                })
            else:
                profile_facts.append({
                    "field": field_name,
                    "value": slot.get("value"),
                    **shared,
                })
        return ToolCall(
            name="record_onboarding_signals",
            arguments={"section_levels": section_levels, "profile_facts": profile_facts},
        )

    return _fake


def _create_thread(SessionLocal) -> UUID:
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home")
        db.add(thread)
        db.commit()
        return thread.id


def _seed_sections(SessionLocal) -> None:
    with SessionLocal() as db:
        for section in ("DS", "CO", "OS", "CN"):
            db.add(
                SelfAssessment(
                    user_id=42,
                    exam_code=SELF_ASSESSMENT_EXAM_CODE,
                    section=section,
                    self_level="basic",
                )
            )
        db.commit()


def _assessments(db) -> dict[str, str]:
    rows = db.scalars(
        select(SelfAssessment)
        .where(SelfAssessment.user_id == 42)
        .order_by(SelfAssessment.section.asc())
    ).all()
    return {row.section: row.self_level for row in rows}


def _last_assistant_text(db, thread_id: UUID) -> str:
    message = db.scalars(
        select(Message)
        .where(Message.thread_id == thread_id, Message.role == "assistant")
        .order_by(Message.created_at.desc(), Message.id.desc())
    ).first()
    assert message is not None
    return "".join(
        part.get("text") or ""
        for part in message.content
        if isinstance(part, dict) and part.get("type") == "text"
    )


def _section_slots(evidence: str, *, value: str = "intermediate", policy: str) -> list[dict]:
    return [_slot(f"sections.{section}", value, evidence, policy) for section in ("DS", "CO", "OS", "CN")]


def _slot(
    field: str,
    value,
    evidence: str,
    policy: str,
    confidence: str = "medium",
    evidence_span: str | None = None,
) -> dict:
    return {
        "field": field,
        "value": value,
        "confidence": confidence,
        "evidence": evidence,
        "evidence_span": evidence if evidence_span is None else evidence_span,
        "commit_policy": policy,
    }
