from __future__ import annotations

import json

import pytest

from app.services.deepseek import ToolCall
from app.services.onboarding.guard import GuardResult
from app.services.onboarding.master import MasterResult, call_master_llm
from app.services.onboarding.runner import (
    _enforce_action_guardrails,
    _updated_dialogue_meta,
)
from app.services.onboarding.state import OnboardingState, ProfileBelief


@pytest.mark.asyncio
async def test_call_master_llm_parses_tool_arguments(monkeypatch) -> None:
    async def fake_request_tool_completion(**_kwargs):
        return ToolCall(
            name="decide_and_reply",
            arguments={
                "next_action": "ask_light_question",
                "reply_text": "再说说四科基础？",
                "focus_topic": "sections",
                "user_intent": "casual",
            },
        )

    monkeypatch.setattr(
        "app.services.deepseek.request_tool_completion",
        fake_request_tool_completion,
    )

    result = await call_master_llm(
        OnboardingState(),
        recent_turns=[{"role": "user", "content": "先聊聊我的情况"}],
        time_context={},
        dialogue_meta={},
        avoid_topics=[],
        pending_field=None,
        plan_ready=False,
    )

    assert result.next_action == "ask_light_question"
    assert result.focus_topic == "sections"
    assert result.last_question_topic == "sections"
    assert result.user_intent == "casual"


@pytest.mark.asyncio
async def test_master_payload_includes_avoid_topics_and_plan_ready(monkeypatch) -> None:
    captured = {}

    async def fake_request_tool_completion(**kwargs):
        captured.update(kwargs)
        return ToolCall(
            name="decide_and_reply",
            arguments={
                "next_action": "answer_only",
                "reply_text": "明白。",
                "user_intent": "casual",
            },
        )

    monkeypatch.setattr(
        "app.services.deepseek.request_tool_completion",
        fake_request_tool_completion,
    )

    await call_master_llm(
        OnboardingState(),
        recent_turns=[],
        time_context={},
        dialogue_meta={"last_assistant_topic": "sections", "no_progress_streak": 1},
        avoid_topics=["sections"],
        pending_field="exam_year",
        plan_ready=False,
    )

    payload = json.loads(captured["messages"][-1]["content"])
    assert payload["avoid_topics"] == ["sections"]
    assert payload["plan_ready"] is False
    assert payload["pending_field"] == "exam_year"
    assert payload["previous_topic"] == "sections"


def test_guardrail_downgrades_ask_light_question_when_topic_in_avoid_list() -> None:
    master = MasterResult(
        next_action="ask_light_question",
        reply="还差四科基础是什么样？",
        focus_topic="sections",
        user_intent="casual",
        last_question_topic="sections",
    )

    action, reply, last_topic = _enforce_action_guardrails(
        master,
        next_state=OnboardingState(),
        dialogue_meta={"last_assistant_topic": "sections"},
        last_round_progress={},
        plan_ready=False,
        pending_field=None,
        avoid_topics=["sections"],
        latest_user_text="再想想",
    )

    assert action == "answer_only"
    assert last_topic is None
    assert reply == "明白。"


def test_guardrail_downgrades_initial_plan_when_state_not_ready() -> None:
    master = MasterResult(
        next_action="generate_initial_plan",
        reply="好的，先给你出一版计划。",
        user_intent="ask_for_plan",
    )

    action, reply, _ = _enforce_action_guardrails(
        master,
        next_state=OnboardingState(),
        dialogue_meta={},
        last_round_progress={},
        plan_ready=False,
        pending_field=None,
        avoid_topics=[],
        latest_user_text="给我计划吧",
    )

    assert action == "generate_assumption_plan"
    assert "保守假设" in reply


def test_guardrail_streak_forces_assumption_plan_when_master_keeps_asking() -> None:
    master = MasterResult(
        next_action="ask_light_question",
        reply="再问一次？",
        focus_topic="time",
        user_intent="casual",
        last_question_topic="time",
    )

    action, _, _ = _enforce_action_guardrails(
        master,
        next_state=OnboardingState(),
        dialogue_meta={"no_progress_streak": 1},
        last_round_progress={},
        plan_ready=False,
        pending_field=None,
        avoid_topics=[],
        latest_user_text="嗯",
    )

    assert action == "generate_assumption_plan"


def test_no_progress_streak_only_counts_plan_required_fact_sources() -> None:
    previous_state = OnboardingState()

    default_meta = _updated_dialogue_meta(
        current={"no_progress_streak": 1},
        previous_state=previous_state,
        guard_result=GuardResult(
            committed_profile={"daily_minutes_weekday": 120},
            belief_updates={
                "daily_minutes_weekday": _belief(120, source="system_default"),
            },
        ),
        last_question_topic=None,
    )
    pending_meta = _updated_dialogue_meta(
        current={"no_progress_streak": 1},
        previous_state=previous_state,
        guard_result=GuardResult(
            pending_proposals={"sections.DS": {"value": "basic"}},
            belief_updates={
                "sections.DS": _belief("basic", source="user_implied", usable_for_plan=False),
            },
        ),
        last_question_topic=None,
    )
    explicit_meta = _updated_dialogue_meta(
        current={"no_progress_streak": 1},
        previous_state=previous_state,
        guard_result=GuardResult(
            committed_profile={"exam_year": 2027},
            belief_updates={
                "exam_year": _belief(2027, source="user_explicit"),
            },
        ),
        last_question_topic=None,
    )

    assert default_meta["no_progress_streak"] == 2
    assert pending_meta["no_progress_streak"] == 2
    assert explicit_meta["no_progress_streak"] == 0


def _belief(value, *, source: str = "user_explicit", usable_for_plan: bool = True) -> ProfileBelief:
    return ProfileBelief(
        value=value,
        confidence="high",
        source=source,
        evidence_span=str(value),
        updated_turn_id=None,
        usable_for_plan=usable_for_plan,
    )
