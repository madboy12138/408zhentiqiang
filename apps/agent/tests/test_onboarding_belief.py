from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date

from app.models import UserProfile
from app.services.onboarding.guard import apply_guard
from app.services.onboarding.harvest import CandidateSlot
from app.services.onboarding.state import (
    BELIEF_FIELD_KEYS,
    OnboardingState,
    ProfileBelief,
    is_complete_picture,
    is_ready_for_initial_plan,
    load_state,
    serialize_profile_beliefs,
)


def test_profile_belief_json_round_trip() -> None:
    belief = ProfileBelief(
        value=2027,
        confidence="high",
        source="user_explicit",
        evidence_span="2027年",
        updated_turn_id="msg-1",
        usable_for_plan=True,
    )

    encoded = json.dumps(asdict(belief), ensure_ascii=False)
    decoded = ProfileBelief(**json.loads(encoded))

    assert decoded == belief


def test_load_state_rebuilds_profile_beliefs_and_missing_degrades_to_empty(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    beliefs = {
        "exam_year": ProfileBelief(
            value=2027,
            confidence="high",
            source="user_explicit",
            evidence_span="2027",
            updated_turn_id=None,
            usable_for_plan=True,
        )
    }

    with SessionLocal() as db:
        db.add(
            UserProfile(
                user_id=42,
                onboarding_meta={"profile_beliefs": serialize_profile_beliefs(beliefs)},
            )
        )
        db.commit()

    with SessionLocal() as db:
        state = load_state(db, user_id=42)
        assert state.beliefs["exam_year"] == beliefs["exam_year"]

        db.get(UserProfile, 42).onboarding_meta = {"profile_beliefs": []}
        db.commit()

    with SessionLocal() as db:
        assert load_state(db, user_id=42).beliefs == {}


def test_is_complete_picture_requires_all_non_default_beliefs() -> None:
    beliefs = _all_beliefs(source="user_explicit")
    assert is_complete_picture(OnboardingState(beliefs=beliefs)) is True

    defaulted = dict(beliefs)
    defaulted["learning_mode"] = _belief("parallel", source="system_default")
    assert is_complete_picture(OnboardingState(beliefs=defaulted)) is False

    missing = dict(beliefs)
    missing.pop("exam_year")
    assert is_complete_picture(OnboardingState(beliefs=missing)) is False


def test_is_ready_for_initial_plan_uses_two_thresholds() -> None:
    beliefs = {
        "sections.DS": _belief("basic"),
        "sections.CO": _belief("basic"),
        "sections.OS": _belief("basic"),
        "sections.CN": _belief("basic"),
        "exam_year": _belief(2027),
        "daily_minutes_weekday": _belief(120, source="system_default"),
        "daily_minutes_weekend": _belief(180, source="system_default"),
        "learning_mode": _belief("parallel", source="system_default"),
    }
    assert is_ready_for_initial_plan(OnboardingState(beliefs=beliefs)) is True

    default_year = dict(beliefs)
    default_year["exam_year"] = _belief(2027, source="system_default")
    assert is_ready_for_initial_plan(OnboardingState(beliefs=default_year)) is False

    implied_section = dict(beliefs)
    implied_section["sections.DS"] = _belief("basic", source="user_implied", usable_for_plan=False)
    assert is_ready_for_initial_plan(OnboardingState(beliefs=implied_section)) is False

    sequential_without_primary = dict(beliefs)
    sequential_without_primary["learning_mode"] = _belief("sequential", source="system_default")
    assert is_ready_for_initial_plan(OnboardingState(beliefs=sequential_without_primary)) is False


def test_guard_writes_belief_sources_for_default_implied_and_confirmed() -> None:
    default_result = apply_guard(
        OnboardingState(),
        [
            CandidateSlot(
                field="daily_minutes_weekday",
                value=120,
                confidence="medium",
                evidence="你帮我定吧",
                evidence_span="你帮我定吧",
                commit_policy="default_allowed",
            )
        ],
        latest_user_text="你帮我定吧",
        today=date(2026, 4, 27),
    )
    assert default_result.belief_updates["daily_minutes_weekday"].source == "system_default"

    pending_result = apply_guard(
        OnboardingState(),
        [
            CandidateSlot(
                field="sections.DS",
                value="intermediate",
                confidence="medium",
                evidence="本科成绩不错",
                evidence_span="本科成绩都不错",
                commit_policy="confirm_first",
            )
        ],
        latest_user_text="我各科本科成绩都不错",
        today=date(2026, 4, 27),
    )
    assert pending_result.belief_updates["sections.DS"].source == "user_implied"

    confirmed_result = apply_guard(
        OnboardingState(
            pending_proposals=pending_result.pending_proposals,
            beliefs=pending_result.belief_updates,
        ),
        [],
        latest_user_text="对",
        today=date(2026, 4, 27),
    )
    assert confirmed_result.belief_updates["sections.DS"].source == "user_implied_confirmed"
    assert confirmed_result.belief_updates["sections.DS"].evidence_span == "对"


def test_guard_discards_slots_without_recent_evidence_span() -> None:
    result = apply_guard(
        OnboardingState(),
        [
            CandidateSlot(
                field="sections.DS",
                value="intermediate",
                confidence="medium",
                evidence="本科成绩不错",
                evidence_span="本科成绩不错",
                commit_policy="confirm_first",
            ),
            CandidateSlot(
                field="daily_minutes_weekday",
                value=120,
                confidence="medium",
                evidence="默认时间",
                evidence_span="默认时间",
                commit_policy="default_allowed",
            ),
        ],
        latest_user_text="嗯嗯",
        recent_user_utterances=["我再想想", "嗯嗯"],
        today=date(2026, 4, 27),
    )

    assert result.pending_proposals == {}
    assert result.belief_updates == {}
    assert {item["reason"] for item in result.discarded} == {"evidence_not_in_recent_dialogue"}


def test_confirm_first_can_use_evidence_from_previous_recent_user_turn() -> None:
    result = apply_guard(
        OnboardingState(),
        [
            CandidateSlot(
                field="sections.DS",
                value="intermediate",
                confidence="medium",
                evidence="本科成绩不错",
                evidence_span="本科成绩都不错",
                commit_policy="confirm_first",
            )
        ],
        latest_user_text="这句话怎么理解？",
        recent_user_utterances=["我各科本科成绩都不错", "这句话怎么理解？"],
        today=date(2026, 4, 27),
    )

    assert set(result.pending_proposals) == {"sections.DS"}
    assert result.belief_updates["sections.DS"].source == "user_implied"


def _all_beliefs(*, source: str) -> dict[str, ProfileBelief]:
    values = {
        "sections.DS": "basic",
        "sections.CO": "basic",
        "sections.OS": "basic",
        "sections.CN": "basic",
        "daily_minutes_weekday": 120,
        "daily_minutes_weekend": 180,
        "learning_mode": "sequential",
        "primary_subject": "DS",
        "exam_year": 2027,
    }
    return {field_name: _belief(values[field_name], source=source) for field_name in BELIEF_FIELD_KEYS}


def _belief(value, *, source: str = "user_explicit", usable_for_plan: bool = True) -> ProfileBelief:
    return ProfileBelief(
        value=value,
        confidence="high",
        source=source,
        evidence_span=str(value),
        updated_turn_id=None,
        usable_for_plan=usable_for_plan,
    )
