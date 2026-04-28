from __future__ import annotations

import json

import pytest

from app.services.onboarding.master import call_master_llm
from app.services.onboarding.policy import CoachingDecision, decide_next_action
from app.services.onboarding.guard import GuardResult
from app.services.onboarding.runner import _updated_dialogue_meta
from app.services.onboarding.state import OnboardingState, ProfileBelief


@pytest.mark.asyncio
async def test_assistant_reply_does_not_expose_internal_terms(monkeypatch) -> None:
    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply": "这个 pending slot 我先不提交。",
            "user_intent": "casual",
            "last_question_topic": "sections",
            "signals": {"mentioned": [], "implied": [], "stated": []},
        }

    monkeypatch.setattr("app.services.deepseek.chat_completion_json", fake_chat_completion_json)

    result = await call_master_llm(
        OnboardingState(),
        recent_turns=[{"role": "user", "content": "先聊聊我的情况"}],
        time_context={},
        decision=_decision("ask_light_question", "sections"),
        dialogue_meta={},
    )

    assert result.fallback_used is True
    assert not _contains_any(result.reply, ["slot", "known", "pending", "gap_hint", "profile_beliefs"])


@pytest.mark.asyncio
async def test_assistant_reply_does_not_echo_user_text(monkeypatch) -> None:
    user_text = "我 2027 年考研，数据结构一般，操作系统比较弱，工作日每天两小时。"

    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply": f"你刚才说{user_text} 我明白了。",
            "user_intent": "give_info",
            "last_question_topic": None,
            "signals": {"mentioned": [], "implied": [], "stated": []},
        }

    monkeypatch.setattr("app.services.deepseek.chat_completion_json", fake_chat_completion_json)

    result = await call_master_llm(
        OnboardingState(),
        recent_turns=[{"role": "user", "content": user_text}],
        time_context={},
        decision=_decision("answer_only", None),
        dialogue_meta={},
    )

    assert result.fallback_used is True
    assert "我2027年考研" not in result.reply.replace(" ", "")


@pytest.mark.asyncio
async def test_same_focus_is_not_asked_in_two_consecutive_master_replies(monkeypatch) -> None:
    async def fake_chat_completion_json(**_kwargs):
        return {
            "reply": "再说说四科基础？",
            "user_intent": "casual",
            "last_question_topic": "sections",
            "signals": {"mentioned": [], "implied": [], "stated": []},
        }

    monkeypatch.setattr("app.services.deepseek.chat_completion_json", fake_chat_completion_json)

    result = await call_master_llm(
        OnboardingState(),
        recent_turns=[{"role": "user", "content": "我还没想好"}],
        time_context={},
        decision=_decision("ask_light_question", "sections"),
        dialogue_meta={"last_assistant_topic": "sections"},
    )

    assert result.fallback_used is True
    assert result.last_question_topic is None
    assert result.reply == "明白。"


def test_avoid_topics_are_not_selected_by_policy() -> None:
    decision = decide_next_action(
        OnboardingState(
            beliefs={
                "learning_mode": _belief("parallel", source="system_default"),
            }
        ),
        dialogue_meta={"last_assistant_topic": "sections"},
        last_round_progress={},
        user_intent="casual",
        latest_user_text="继续",
    )

    assert decision.focus_topic == "year"
    assert decision.avoid_topics == ["sections"]


def test_master_payload_carries_previous_topic_for_prompt_guidance() -> None:
    from app.services.onboarding.master import _build_messages

    messages = _build_messages(
        OnboardingState(),
        recent_turns=[],
        time_context={},
        decision=_decision("ask_light_question", "sections"),
        dialogue_meta={"last_assistant_topic": "sections"},
    )

    payload = json.loads(messages[-1]["content"])
    assert payload["previous_topic"] == "sections"


def test_no_progress_streak_only_counts_plan_required_fact_sources() -> None:
    previous_state = OnboardingState()
    decision = _decision("answer_only", None)

    default_meta = _updated_dialogue_meta(
        current={"no_progress_streak": 1},
        previous_state=previous_state,
        guard_result=GuardResult(
            committed_profile={"daily_minutes_weekday": 120},
            belief_updates={
                "daily_minutes_weekday": _belief(120, source="system_default"),
            },
        ),
        decision=decision,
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
        decision=decision,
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
        decision=decision,
        last_question_topic=None,
    )

    assert default_meta["no_progress_streak"] == 2
    assert pending_meta["no_progress_streak"] == 2
    assert explicit_meta["no_progress_streak"] == 0


def _decision(next_action: str, focus_topic: str | None) -> CoachingDecision:
    return CoachingDecision(
        next_action=next_action,
        focus_topic=focus_topic,
        conversation_goal="测试目标",
        avoid_topics=[],
    )


def _belief(value, *, source: str = "user_explicit", usable_for_plan: bool = True) -> ProfileBelief:
    return ProfileBelief(
        value=value,
        confidence="high",
        source=source,
        evidence_span=str(value),
        updated_turn_id=None,
        usable_for_plan=usable_for_plan,
    )


def _contains_any(text: str, terms: list[str]) -> bool:
    lowered = text.lower()
    return any(term in lowered for term in terms)
