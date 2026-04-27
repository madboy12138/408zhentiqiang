"""Layer 3: Guard.

Guard 是唯一的提交决策层。它把 Harvest 候选槽位路由为 profile 写入、
pending proposal 或丢弃，并维护 pending proposal 的 2 轮 TTL。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.cards.self_assessment import SECTIONS
from app.services.onboarding.aliases import normalize_level, normalize_section
from app.services.onboarding.harvest import CandidateSlot
from app.services.onboarding.stage import LEVELS
from app.services.onboarding.state import OnboardingState, PROFILE_FIELDS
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
}

_SECTION_NAMES = {
    "DS": "数据结构",
    "CO": "计算机组成",
    "OS": "操作系统",
    "CN": "计算机网络",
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
    commit_policy: str


@dataclass
class GuardResult:
    committed_sections: dict[str, str] = field(default_factory=dict)
    committed_profile: dict[str, Any] = field(default_factory=dict)
    pending_proposals: dict[str, dict[str, Any]] = field(default_factory=dict)
    discarded: list[dict[str, Any]] = field(default_factory=list)
    consumed_pending: dict[str, Any] = field(default_factory=dict)

    def has_commits(self) -> bool:
        return bool(self.committed_sections or self.committed_profile)


def apply_guard(
    state: OnboardingState,
    candidate_slots: list[CandidateSlot],
    *,
    latest_user_text: str,
    today: date | None = None,
) -> GuardResult:
    today = today or today_shanghai()
    pending = _normalize_pending_pool(state.pending_proposals)
    slots, discarded = _normalize_slots(candidate_slots, today=today)

    result = GuardResult(discarded=discarded)
    latest = str(latest_user_text or "").strip()
    affirmative = _is_affirmation(latest)
    denied = _is_denial(latest)
    conflicting_fields = _conflicting_pending_fields(pending, slots)

    if denied:
        pending.clear()
    elif affirmative:
        for field_name, proposal in list(pending.items()):
            if field_name in conflicting_fields:
                continue
            if _commit_pending(result, proposal, today=today):
                result.consumed_pending[field_name] = proposal.get("value")
            pending.pop(field_name, None)
    else:
        pending = _age_pending_pool(pending)

    for slot in slots:
        if slot.field in pending and pending[slot.field].get("value") != slot.value:
            pending.pop(slot.field, None)

        if slot.commit_policy == "do_not_commit":
            result.discarded.append(_discard(slot, "policy_do_not_commit"))
            continue

        if slot.commit_policy == "confirm_first":
            pending[slot.field] = _proposal_from_slot(slot)
            continue

        if slot.commit_policy == "default_allowed":
            if slot.field in DEFAULT_ALLOWED and slot.field not in NEVER_DEFAULT:
                _commit_slot(result, slot)
                pending.pop(slot.field, None)
            else:
                result.discarded.append(_discard(slot, "default_not_allowed"))
            continue

        if slot.commit_policy == "commit_now":
            if _evidence_from_latest(slot.evidence, latest):
                _commit_slot(result, slot)
                pending.pop(slot.field, None)
            else:
                result.discarded.append(_discard(slot, "evidence_not_from_latest_user"))
            continue

        result.discarded.append(_discard(slot, "unknown_policy"))

    result.pending_proposals = pending
    return result


def build_gap_hint(state: OnboardingState) -> str:
    if state.pending_proposals:
        fields = "、".join(_human_field_name(field_name) for field_name in state.pending_proposals)
        return f"用户前面有待确认的推断：{fields}，可以先自然确认一下。"

    missing_sections = state.missing_sections()
    if len(missing_sections) == len(SECTIONS):
        return "用户还没有提到四科各科基础，可以自然地在合适时机了解一下。"
    if missing_sections:
        names = "、".join(_SECTION_NAMES.get(section, section) for section in missing_sections)
        return f"用户还没有提到{names}的基础，可以顺着话题补问。"

    missing_profile = state.missing_profile()
    if "daily_minutes_weekday" in missing_profile or "daily_minutes_weekend" in missing_profile:
        return "用户还没有说明工作日和周末每天能学多久，可以自然了解一下时间投入。"
    if "learning_mode" in missing_profile:
        return "用户还没有提到偏好的学习节奏，可以自然了解是一门一门攻还是几门同时推进。"
    if "primary_subject" in missing_profile:
        return "用户选择一门一门攻时，还没有说明想先主攻哪科，可以自然确认。"
    if "exam_year" in missing_profile:
        return "用户还没有提到准备哪年考，可以自然确认目标年份。"
    return "用户画像已基本齐，可以自然询问是先做 8 题诊断还是直接看大致计划。"


def is_ready_after_guard(state: OnboardingState, result: GuardResult) -> bool:
    sections = dict(state.sections)
    sections.update(result.committed_sections)
    if any(sections.get(section) is None for section in SECTIONS):
        return False

    profile = state.profile_values()
    profile.update(result.committed_profile)
    if profile.get("daily_minutes_weekday") is None:
        return False
    if profile.get("daily_minutes_weekend") is None:
        return False
    if profile.get("learning_mode") is None:
        return False
    if profile.get("learning_mode") == "sequential" and not profile.get("primary_subject"):
        return False
    if profile.get("exam_year") is None:
        return False
    return True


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
            discarded.append(
                {
                    "field": getattr(slot, "field", None),
                    "value": getattr(slot, "value", None),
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


def _commit_pending(result: GuardResult, proposal: dict[str, Any], *, today: date) -> bool:
    field_name = _normalize_field_name(str(proposal.get("field") or ""))
    if field_name is None:
        return False
    value = _normalize_value(field_name, proposal.get("value"), today=today)
    if value is None:
        return False
    _commit_field(result, field_name, value)
    return True


def _commit_slot(result: GuardResult, slot: NormalizedSlot) -> None:
    _commit_field(result, slot.field, slot.value)


def _commit_field(result: GuardResult, field_name: str, value: Any) -> None:
    if field_name.startswith("sections."):
        result.committed_sections[field_name.split(".", 1)[1]] = value
        return
    result.committed_profile[field_name] = value


def _is_affirmation(text: str) -> bool:
    compact = _compact(text)
    return bool(_AFFIRM_RE.match(compact))


def _is_denial(text: str) -> bool:
    return bool(_DENY_RE.search(text))


def _evidence_from_latest(evidence: str, latest_user_text: str) -> bool:
    if not evidence.strip() or not latest_user_text.strip():
        return False
    compact_evidence = _compact(evidence)
    compact_latest = _compact(latest_user_text)
    return compact_evidence in compact_latest or compact_latest in compact_evidence


def _compact(text: str) -> str:
    return re.sub(r"[\s，。！？!?,.;；:：\"'“”‘’、（）()\[\]{}-]+", "", str(text or "")).lower()


def _discard(slot: NormalizedSlot, reason: str) -> dict[str, Any]:
    return {
        "field": slot.field,
        "value": slot.value,
        "confidence": slot.confidence,
        "evidence": slot.evidence,
        "commit_policy": slot.commit_policy,
        "reason": reason,
    }


def _human_field_name(field_name: str) -> str:
    if field_name.startswith("sections."):
        section = field_name.split(".", 1)[1]
        return _SECTION_NAMES.get(section, section)
    mapping = {
        "daily_minutes_weekday": "工作日学习时间",
        "daily_minutes_weekend": "周末学习时间",
        "learning_mode": "学习节奏",
        "primary_subject": "主攻科目",
        "exam_year": "考试年份",
    }
    return mapping.get(field_name, field_name)
