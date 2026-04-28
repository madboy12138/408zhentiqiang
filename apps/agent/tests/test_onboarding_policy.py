from __future__ import annotations

from app.services.onboarding.policy import decide_next_action
from app.services.onboarding.state import OnboardingState, ProfileBelief


def test_ask_for_plan_when_ready_generates_initial_plan() -> None:
    decision = decide_next_action(
        _ready_state(),
        dialogue_meta={},
        user_intent="ask_for_plan",
        latest_user_text="直接生成计划",
    )

    assert decision.next_action == "generate_initial_plan"
    assert decision.focus_topic is None


def test_ask_for_plan_with_missing_low_risk_field_still_generates_initial_plan() -> None:
    state = _ready_state()
    state.beliefs.pop("daily_minutes_weekend")

    decision = decide_next_action(
        state,
        dialogue_meta={},
        user_intent="ask_for_plan",
        latest_user_text="直接生成计划",
    )

    assert decision.next_action == "generate_initial_plan"


def test_ask_for_plan_missing_exam_year_falls_back_to_assumption_plan() -> None:
    state = _ready_state()
    state.beliefs.pop("exam_year")

    decision = decide_next_action(
        state,
        dialogue_meta={},
        user_intent="ask_for_plan",
        latest_user_text="直接生成计划",
    )

    # 用户明确要计划但 ready_for_plan 不满足 → 直接走 assumption_plan，
    # 由 runner 注入兜底 belief，避免反复追问把用户卡住。
    assert decision.next_action == "generate_assumption_plan"


def test_pending_proposals_confirm_first() -> None:
    state = OnboardingState(
        pending_proposals={
            "daily_minutes_weekday": {
                "field": "daily_minutes_weekday",
                "value": 120,
            }
        }
    )

    decision = decide_next_action(
        state,
        dialogue_meta={},
        user_intent="casual",
        latest_user_text="嗯",
    )

    assert decision.next_action == "confirm_pending"
    assert decision.focus_topic == "time"


def test_avoid_topics_skips_last_assistant_topic_without_progress() -> None:
    state = _empty_state_with_year_missing_too()

    decision = decide_next_action(
        state,
        dialogue_meta={"last_assistant_topic": "sections"},
        last_round_progress={},
        user_intent="casual",
        latest_user_text="继续",
    )

    assert decision.next_action == "ask_light_question"
    assert decision.focus_topic == "year"
    assert decision.avoid_topics == ["sections"]


def test_avoid_topics_allows_last_assistant_topic_after_progress() -> None:
    state = _empty_state_with_year_missing_too()

    decision = decide_next_action(
        state,
        dialogue_meta={"last_assistant_topic": "sections"},
        last_round_progress={"sections": True},
        user_intent="casual",
        latest_user_text="DS 基础一般",
    )

    assert decision.next_action == "ask_light_question"
    assert decision.focus_topic == "sections"
    assert decision.avoid_topics == []


def test_no_progress_streak_answers_or_generates_by_readiness() -> None:
    not_ready = decide_next_action(
        OnboardingState(),
        dialogue_meta={"no_progress_streak": 2},
        user_intent="casual",
        latest_user_text="再说",
    )
    ready = decide_next_action(
        _ready_state(),
        dialogue_meta={"no_progress_streak": 2},
        user_intent="casual",
        latest_user_text="再说",
    )

    assert not_ready.next_action == "generate_assumption_plan"
    assert ready.next_action == "generate_initial_plan"


def test_deny_answers_only() -> None:
    decision = decide_next_action(
        OnboardingState(),
        dialogue_meta={},
        user_intent="deny",
        latest_user_text="不对",
    )

    assert decision.next_action == "answer_only"
    assert decision.focus_topic is None


def _ready_state() -> OnboardingState:
    return OnboardingState(
        beliefs={
            "sections.DS": _belief("basic"),
            "sections.CO": _belief("basic"),
            "sections.OS": _belief("basic"),
            "sections.CN": _belief("basic"),
            "exam_year": _belief(2027),
            "daily_minutes_weekday": _belief(120, source="system_default"),
            "daily_minutes_weekend": _belief(180, source="system_default"),
            "learning_mode": _belief("parallel", source="system_default"),
        }
    )


def _empty_state_with_year_missing_too() -> OnboardingState:
    return OnboardingState(
        beliefs={
            "daily_minutes_weekday": _belief(120, source="system_default"),
            "daily_minutes_weekend": _belief(180, source="system_default"),
            "learning_mode": _belief("parallel", source="system_default"),
        }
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
