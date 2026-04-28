"""Layer 3: Guard.

Guard 是唯一的提交决策层。它把 Harvest 候选槽位路由为 profile 写入、
pending proposal 或丢弃，并维护 pending proposal 的 2 轮 TTL。
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

logger = logging.getLogger(__name__)

from app.cards.self_assessment import SECTIONS
from app.services.onboarding.aliases import normalize_level, normalize_section
from app.services.onboarding.harvest import CandidateSlot
from app.services.onboarding.stage import LEVELS
from app.services.onboarding.state import (
    OnboardingState,
    PROFILE_FIELDS,
    ProfileBelief,
    is_complete_picture,
    is_ready_for_initial_plan,
)
from app.services.onboarding.time_context import today_shanghai, valid_exam_years


PENDING_TTL_TURNS = 2

NEVER_DEFAULT = {
    "sections.DS",
    "sections.CO",
    "sections.OS",
    "sections.CN",
    "exam_year",
}

DEFAULT_ALLOWED = {
    "daily_minutes_weekday",
    "daily_minutes_weekend",
    "learning_mode",
    "primary_subject",
}

_AFFIRM_RE = re.compile(r"^(对|可以|就这样|好的?|好|行|嗯|没问题|是的|确认)[。！!，,.\s]*$")
_DENY_RE = re.compile(r"(不对|不是|别|不用|不要|算了|否|改成|更正|重新)")
_VALID_MODES = {"sequential", "parallel"}


@dataclass(frozen=True)
class NormalizedSlot:
    field: str
    value: Any
    confidence: str
    evidence: str
    evidence_span: str
    commit_policy: str


@dataclass
class GuardResult:
    committed_sections: dict[str, str] = field(default_factory=dict)
    committed_profile: dict[str, Any] = field(default_factory=dict)
    pending_proposals: dict[str, dict[str, Any]] = field(default_factory=dict)
    discarded: list[dict[str, Any]] = field(default_factory=list)
    consumed_pending: dict[str, Any] = field(default_factory=dict)
    belief_updates: dict[str, ProfileBelief] = field(default_factory=dict)

    def has_commits(self) -> bool:
        return bool(self.committed_sections or self.committed_profile)


def apply_guard(
    state: OnboardingState,
    candidate_slots: list[CandidateSlot],
    *,
    latest_user_text: str,
    recent_user_utterances: list[str] | None = None,
    today: date | None = None,
) -> GuardResult:
    today = today or today_shanghai()
    pending = _normalize_pending_pool(state.pending_proposals)
    slots, discarded = _normalize_slots(candidate_slots, today=today)

    result = GuardResult(discarded=discarded)
    latest = str(latest_user_text or "").strip()
    recent_text = _merged_recent_user_text(recent_user_utterances, latest_user_text=latest)
    affirmative = _is_affirmation(latest)
    denied = _is_denial(latest)
    conflicting_fields = _conflicting_pending_fields(pending, slots)

    if denied:
        pending.clear()
    elif affirmative:
        for field_name, proposal in list(pending.items()):
            if field_name in conflicting_fields:
                continue
            if _commit_pending(result, proposal, today=today, latest_user_text=latest):
                result.consumed_pending[field_name] = proposal.get("value")
            pending.pop(field_name, None)
    else:
        pending = _age_pending_pool(pending)

    for slot in slots:
        if not _evidence_span_in_recent_dialogue(slot.evidence_span, recent_text):
            result.discarded.append(_discard(slot, "evidence_not_in_recent_dialogue"))
            continue

        if slot.field in pending and pending[slot.field].get("value") != slot.value:
            pending.pop(slot.field, None)

        if slot.commit_policy == "do_not_commit":
            result.discarded.append(_discard(slot, "policy_do_not_commit"))
            continue

        if slot.commit_policy == "confirm_first":
            pending[slot.field] = _proposal_from_slot(slot)
            result.belief_updates[slot.field] = _belief_from_slot(
                slot,
                source="user_implied",
                usable_for_plan=False,
            )
            continue

        if slot.commit_policy == "default_allowed":
            if slot.field in DEFAULT_ALLOWED and slot.field not in NEVER_DEFAULT:
                _commit_slot(result, slot, source="system_default", usable_for_plan=True)
                pending.pop(slot.field, None)
            else:
                result.discarded.append(_discard(slot, "default_not_allowed"))
            continue

        if slot.commit_policy == "commit_now":
            if _evidence_span_in_latest(slot.evidence_span, latest):
                _commit_slot(result, slot, source="user_explicit", usable_for_plan=True)
                pending.pop(slot.field, None)
            else:
                result.discarded.append(_discard(slot, "evidence_not_from_latest_user"))
            continue

        result.discarded.append(_discard(slot, "unknown_policy"))

    result.pending_proposals = pending
    logger.warning(
        "[onboarding] guard committed_sections=%s committed_profile=%s pending=%s discarded=%s consumed_pending=%s",
        result.committed_sections,
        result.committed_profile,
        list(pending.keys()),
        [(d.get("field"), d.get("reason")) for d in result.discarded],
        list(result.consumed_pending.keys()),
    )
    return result


def is_complete_picture_after_guard(state: OnboardingState, result: GuardResult) -> bool:
    return is_complete_picture(_state_with_belief_updates(state, result))


def is_ready_for_initial_plan_after_guard(state: OnboardingState, result: GuardResult) -> bool:
    return is_ready_for_initial_plan(_state_with_belief_updates(state, result))


def _normalize_slots(
    candidate_slots: list[CandidateSlot],
    *,
    today: date,
) -> tuple[list[NormalizedSlot], list[dict[str, Any]]]:
    normalized: list[NormalizedSlot] = []
    discarded: list[dict[str, Any]] = []
    for slot in candidate_slots:
        normalized_slot = _normalize_slot(slot, today=today)
        if normalized_slot is None:
            field_v = getattr(slot, "field", None)
            value_v = getattr(slot, "value", None)
            logger.warning(
                "[onboarding] guard normalize_reject field=%s value=%r evidence_span=%r",
                field_v,
                value_v,
                getattr(slot, "evidence_span", None),
            )
            discarded.append(
                {
                    "field": field_v,
                    "value": value_v,
                    "reason": "invalid_field_or_value",
                }
            )
            continue
        normalized.append(normalized_slot)
    return normalized, discarded


def _normalize_slot(slot: CandidateSlot, *, today: date) -> NormalizedSlot | None:
    field_name = _normalize_field_name(slot.field)
    if field_name is None:
        return None
    value = _normalize_value(field_name, slot.value, today=today)
    if value is None:
        return None
    return NormalizedSlot(
        field=field_name,
        value=value,
        confidence=slot.confidence,
        evidence=slot.evidence,
        evidence_span=slot.evidence_span,
        commit_policy=slot.commit_policy,
    )


def _normalize_field_name(field_name: str) -> str | None:
    raw = str(field_name or "").strip()
    if raw.startswith("profile."):
        raw = raw.split(".", 1)[1]
    if raw.startswith("sections."):
        section = normalize_section(raw.split(".", 1)[1])
        return f"sections.{section}" if section in SECTIONS else None
    if raw in PROFILE_FIELDS:
        return raw
    return None


def _normalize_value(field_name: str, value: Any, *, today: date) -> Any:
    if field_name.startswith("sections."):
        level = normalize_level(value)
        return level if level in LEVELS else None
    if field_name in {"daily_minutes_weekday", "daily_minutes_weekend"}:
        minutes = _coerce_int(value)
        if minutes is None:
            return None
        if 1 <= minutes <= 12:
            minutes *= 60
        return minutes if 60 <= minutes <= 720 else None
    if field_name == "learning_mode":
        mode = str(value or "").strip()
        return mode if mode in _VALID_MODES else None
    if field_name == "primary_subject":
        section = normalize_section(value)
        return section if section in SECTIONS else None
    if field_name == "exam_year":
        year = _coerce_int(value)
        if year is None:
            return None
        return year if year in set(valid_exam_years(today)) else None
    return None


def _coerce_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        if text.isdigit():
            return int(text)
    return None


def _normalize_pending_pool(raw: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict):
        return {}
    pending: dict[str, dict[str, Any]] = {}
    for field_name, proposal in raw.items():
        if not isinstance(proposal, dict):
            continue
        normalized_field = _normalize_field_name(field_name)
        if normalized_field is None:
            continue
        try:
            turns_remaining = int(proposal.get("turns_remaining", PENDING_TTL_TURNS))
        except (TypeError, ValueError):
            turns_remaining = PENDING_TTL_TURNS
        pending[normalized_field] = {
            "field": normalized_field,
            "value": proposal.get("value"),
            "confidence": str(proposal.get("confidence") or "medium"),
            "evidence": str(proposal.get("evidence") or ""),
            "evidence_span": str(proposal.get("evidence_span") or ""),
            "turns_remaining": turns_remaining,
        }
    return pending


def _age_pending_pool(pending: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    aged: dict[str, dict[str, Any]] = {}
    for field_name, proposal in pending.items():
        turns_remaining = int(proposal.get("turns_remaining") or 0) - 1
        if turns_remaining <= 0:
            continue
        aged[field_name] = {**proposal, "turns_remaining": turns_remaining}
    return aged


def _proposal_from_slot(slot: NormalizedSlot) -> dict[str, Any]:
    return {
        "field": slot.field,
        "value": slot.value,
        "confidence": slot.confidence,
        "evidence": slot.evidence,
        "evidence_span": slot.evidence_span,
        "turns_remaining": PENDING_TTL_TURNS,
    }


def _conflicting_pending_fields(
    pending: dict[str, dict[str, Any]], slots: list[NormalizedSlot]
) -> set[str]:
    conflicts: set[str] = set()
    for slot in slots:
        proposal = pending.get(slot.field)
        if proposal is not None and proposal.get("value") != slot.value:
            conflicts.add(slot.field)
    return conflicts


def _commit_pending(
    result: GuardResult,
    proposal: dict[str, Any],
    *,
    today: date,
    latest_user_text: str,
) -> bool:
    field_name = _normalize_field_name(str(proposal.get("field") or ""))
    if field_name is None:
        return False
    value = _normalize_value(field_name, proposal.get("value"), today=today)
    if value is None:
        return False
    _commit_field(
        result,
        field_name,
        value,
        confidence=str(proposal.get("confidence") or "medium"),
        source="user_implied_confirmed",
        evidence_span=latest_user_text,
        usable_for_plan=True,
    )
    return True


def _commit_slot(
    result: GuardResult,
    slot: NormalizedSlot,
    *,
    source: str,
    usable_for_plan: bool,
) -> None:
    _commit_field(
        result,
        slot.field,
        slot.value,
        confidence=slot.confidence,
        source=source,
        evidence_span=slot.evidence_span,
        usable_for_plan=usable_for_plan,
    )


def _commit_field(
    result: GuardResult,
    field_name: str,
    value: Any,
    *,
    confidence: str,
    source: str,
    evidence_span: str,
    usable_for_plan: bool,
) -> None:
    if field_name.startswith("sections."):
        result.committed_sections[field_name.split(".", 1)[1]] = value
    else:
        result.committed_profile[field_name] = value
    result.belief_updates[field_name] = ProfileBelief(
        value=value,
        confidence=confidence,
        source=source,
        evidence_span=evidence_span,
        updated_turn_id=None,
        usable_for_plan=usable_for_plan,
    )


def _is_affirmation(text: str) -> bool:
    compact = _compact(text)
    return bool(_AFFIRM_RE.match(compact))


def _is_denial(text: str) -> bool:
    return bool(_DENY_RE.search(text))


def _evidence_span_in_latest(span: str, latest_user_text: str) -> bool:
    return _evidence_span_grounded_in_text(span, latest_user_text)


def _evidence_span_in_recent_dialogue(span: str, recent_user_text: str) -> bool:
    return _evidence_span_grounded_in_text(span, recent_user_text)


def _evidence_span_in_text(span: str, text: str) -> bool:
    if not span.strip() or not text.strip():
        return False
    compact_latest = _compact(text)
    compact_span = _compact(span)
    return bool(compact_span and compact_span in compact_latest)


def _evidence_span_grounded_in_text(span: str, text: str) -> bool:
    if not span.strip() or not text.strip():
        return False
    compact_text = _compact(text)
    compact_span = _compact(span)
    if not compact_span or not compact_text:
        return False
    if compact_span in compact_text:
        return True
    for run in re.findall(r"[一-鿿]{2,}", compact_span):
        if run in compact_text:
            return True
    return False


def _merged_recent_user_text(
    recent_user_utterances: list[str] | None,
    *,
    latest_user_text: str,
) -> str:
    if recent_user_utterances is None:
        return latest_user_text
    return "\n".join(str(item or "") for item in recent_user_utterances[-2:])


def _compact(text: str) -> str:
    return re.sub(r"[\s，。！？!?,.;；:：\"'“”‘’、（）()\[\]{}-]+", "", str(text or "")).lower()


def _discard(slot: NormalizedSlot, reason: str) -> dict[str, Any]:
    return {
        "field": slot.field,
        "value": slot.value,
        "confidence": slot.confidence,
        "evidence": slot.evidence,
        "evidence_span": slot.evidence_span,
        "commit_policy": slot.commit_policy,
        "reason": reason,
    }


def _belief_from_slot(
    slot: NormalizedSlot,
    *,
    source: str,
    usable_for_plan: bool,
) -> ProfileBelief:
    return ProfileBelief(
        value=slot.value,
        confidence=slot.confidence,
        source=source,
        evidence_span=slot.evidence_span,
        updated_turn_id=None,
        usable_for_plan=usable_for_plan,
    )


def _state_with_belief_updates(state: OnboardingState, result: GuardResult) -> OnboardingState:
    next_state = OnboardingState(
        sections=dict(state.sections),
        daily_minutes_weekday=state.daily_minutes_weekday,
        daily_minutes_weekend=state.daily_minutes_weekend,
        learning_mode=state.learning_mode,
        primary_subject=state.primary_subject,
        exam_year=state.exam_year,
        current_stage=state.current_stage,
        pending_proposals=dict(result.pending_proposals),
        beliefs={**state.beliefs, **result.belief_updates},
    )
    return next_state
