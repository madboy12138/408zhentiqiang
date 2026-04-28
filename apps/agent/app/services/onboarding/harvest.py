"""Layer 2: Harvest LLM.

Harvest 只做严格候选槽位抽取。它可以利用 Master 的 implied 信号，但不写库。
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

from app.cards.self_assessment import SECTIONS
from app.core.config import AGENT_HARVEST_TASK, settings
from app.services import deepseek
from app.services.onboarding.master import PictureSignal, serialize_signals
from app.services.onboarding.prompt_loader import load_prompt
from app.services.onboarding.state import OnboardingState

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CandidateSlot:
    field: str
    value: Any
    confidence: str
    evidence: str
    evidence_span: str
    commit_policy: str


_PROMPT_BODY: str | None = None
_CONFIDENCE = {"high", "medium", "low"}
_POLICIES = {"commit_now", "confirm_first", "default_allowed", "do_not_commit"}
_EXPLICIT_ALL_SECTIONS_RE = re.compile(r"(全都|全部|四科|四门|各科|每科)")
_PLAIN_ALL_RE = re.compile(r"都")
_BASIC_RE = re.compile(r"(挺弱|薄弱|基础差|基础弱|比较弱|很弱|都弱|基础薄|不太会|较弱)")
_NONE_RE = re.compile(r"(零基础|没学过|没怎么学|完全不会|没基础|没有基础)")
_NEGATED_WEAK_RE = re.compile(r"(不是|不算|没有|并不|不太).{0,4}(弱|薄弱|基础差|零基础|没学过|没基础)")
_SEQUENTIAL_RE = re.compile(r"(一门一门|一科一科|逐科|单科|按科目|先补|先学|先攻|主攻)")
_PARALLEL_RE = re.compile(r"(几门同时|同时推进|一起学|并行|穿插)")


def _get_prompt() -> str:
    global _PROMPT_BODY
    if _PROMPT_BODY is None:
        _meta, body = load_prompt("harvest.md")
        _PROMPT_BODY = body
    return _PROMPT_BODY


def _build_messages(
    state: OnboardingState,
    *,
    user_utterances: list[str],
    signals: dict[str, list[PictureSignal]],
    time_context: dict[str, Any],
) -> list[dict[str, str]]:
    payload = {
        "user_utterances": user_utterances[-2:],
        "signals": serialize_signals(signals),
        "picture_state": state.to_picture_dict(),
        "time_context": time_context,
    }
    return [
        {"role": "system", "content": _get_prompt()},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


async def call_harvest_llm(
    state: OnboardingState,
    *,
    user_utterances: list[str],
    signals: dict[str, list[PictureSignal]],
    time_context: dict[str, Any],
) -> list[CandidateSlot]:
    messages = _build_messages(
        state,
        user_utterances=user_utterances,
        signals=signals,
        time_context=time_context,
    )
    try:
        raw = await deepseek.chat_completion_json(
            messages=messages,
            timeout_seconds=settings.onboarding_dialog_llm_timeout_seconds,
            temperature=0.0,
            task=AGENT_HARVEST_TASK,
        )
    except deepseek.DeepSeekError as exc:
        logger.warning("[onboarding] harvest fallback=llm_error err=%s", exc)
        return []
    slots = _parse_harvest_payload(raw)
    logger.warning(
        "[onboarding] harvest ok slots=%d fields=%s",
        len(slots),
        [f"{slot.field}:{slot.commit_policy}" for slot in slots],
    )
    return slots


def deterministic_section_slots(user_text: str) -> list[CandidateSlot]:
    raw = str(user_text or "").strip()
    compact = _compact(raw)
    if not compact:
        return []

    has_explicit_all_scope = bool(_EXPLICIT_ALL_SECTIONS_RE.search(compact))
    if _NEGATED_WEAK_RE.search(compact):
        return []

    value = ""
    if _NONE_RE.search(compact) and (has_explicit_all_scope or _PLAIN_ALL_RE.search(compact)):
        value = "none"
    elif has_explicit_all_scope and _BASIC_RE.search(compact):
        value = "basic"
    if not value:
        return []

    return [
        CandidateSlot(
            field=f"sections.{section}",
            value=value,
            confidence="high",
            evidence=raw,
            evidence_span=raw,
            commit_policy="commit_now",
        )
        for section in SECTIONS
    ]


def deterministic_profile_slots(user_text: str) -> list[CandidateSlot]:
    raw = str(user_text or "").strip()
    compact = _compact(raw)
    if not compact:
        return []

    slots: list[CandidateSlot] = []
    if _PARALLEL_RE.search(compact):
        slots.append(
            CandidateSlot(
                field="learning_mode",
                value="parallel",
                confidence="high",
                evidence=raw,
                evidence_span=raw,
                commit_policy="commit_now",
            )
        )
    elif _SEQUENTIAL_RE.search(compact):
        slots.append(
            CandidateSlot(
                field="learning_mode",
                value="sequential",
                confidence="high",
                evidence=raw,
                evidence_span=raw,
                commit_policy="commit_now",
            )
        )
    return slots


def _parse_harvest_payload(raw: Any) -> list[CandidateSlot]:
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict):
        items = raw.get("candidate_slots")
    else:
        return []
    if not isinstance(items, list):
        return []

    slots: list[CandidateSlot] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        field_name = str(item.get("field") or "").strip()
        if not field_name:
            continue
        confidence = str(item.get("confidence") or "low").strip()
        policy = str(item.get("commit_policy") or "do_not_commit").strip()
        slots.append(
            CandidateSlot(
                field=field_name,
                value=item.get("value"),
                confidence=confidence if confidence in _CONFIDENCE else "low",
                evidence=str(item.get("evidence") or "").strip(),
                evidence_span=str(item.get("evidence_span") or "").strip(),
                commit_policy=policy if policy in _POLICIES else "do_not_commit",
            )
        )
    return slots


def _compact(text: str) -> str:
    return re.sub(r"[\s，。！？!?,.;；:：\"'“”‘’、（）()\[\]{}-]+", "", str(text or "")).lower()
