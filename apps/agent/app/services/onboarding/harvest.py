"""Layer 2: Harvest LLM.

Harvest 只做严格候选槽位抽取。它可以利用 Master 的 implied 信号，但不写库。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from app.core.config import settings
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
    commit_policy: str


_PROMPT_BODY: str | None = None
_CONFIDENCE = {"high", "medium", "low"}
_POLICIES = {"commit_now", "confirm_first", "default_allowed", "do_not_commit"}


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
) -> list[dict[str, str]]:
    payload = {
        "user_utterances": user_utterances[-2:],
        "signals": serialize_signals(signals),
        "picture_state": state.to_picture_dict(),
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
) -> list[CandidateSlot]:
    messages = _build_messages(state, user_utterances=user_utterances, signals=signals)
    try:
        raw = await deepseek.chat_completion_json(
            messages=messages,
            timeout_seconds=settings.onboarding_dialog_llm_timeout_seconds,
            temperature=0.0,
        )
    except deepseek.DeepSeekError as exc:
        logger.warning("onboarding harvest LLM failed: %s", exc)
        return []
    return _parse_harvest_payload(raw)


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
                commit_policy=policy if policy in _POLICIES else "do_not_commit",
            )
        )
    return slots
