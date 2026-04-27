"""Layer 1: Master LLM.

Master 优先保证对话自然度。它只生成回复和信号，不写库、不判断是否提交。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings
from app.services import deepseek
from app.services.onboarding.prompt_loader import load_prompt
from app.services.onboarding.state import OnboardingState

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PictureSignal:
    field: str
    value: Any
    evidence: str


@dataclass(frozen=True)
class MasterResult:
    reply: str
    signals: dict[str, list[PictureSignal]] = field(
        default_factory=lambda: {"mentioned": [], "implied": [], "stated": []}
    )


_PROMPT_BODY: str | None = None
_SIGNAL_BUCKETS = ("mentioned", "implied", "stated")


def _get_prompt() -> str:
    global _PROMPT_BODY
    if _PROMPT_BODY is None:
        _meta, body = load_prompt("picture_master.md")
        _PROMPT_BODY = body
    return _PROMPT_BODY


def _build_messages(
    state: OnboardingState,
    *,
    recent_turns: list[dict[str, str]],
    time_context: dict,
    gap_hint: str,
) -> list[dict[str, str]]:
    payload = {
        "picture_state": state.render_picture_state(),
        "recent_turns": recent_turns[-10:],
        "time": time_context,
        "gap_hint": gap_hint,
    }
    return [
        {"role": "system", "content": _get_prompt()},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


async def call_master_llm(
    state: OnboardingState,
    *,
    recent_turns: list[dict[str, str]],
    time_context: dict,
    gap_hint: str,
) -> MasterResult:
    messages = _build_messages(
        state,
        recent_turns=recent_turns,
        time_context=time_context,
        gap_hint=gap_hint,
    )
    try:
        raw = await deepseek.chat_completion_json(
            messages=messages,
            timeout_seconds=settings.onboarding_dialog_llm_timeout_seconds,
            temperature=0.6,
        )
    except deepseek.DeepSeekError as exc:
        logger.warning("onboarding master LLM failed: %s", exc)
        return MasterResult(reply=_fallback_reply(gap_hint))

    result = _parse_master_payload(raw)
    if not result.reply:
        return MasterResult(reply=_fallback_reply(gap_hint), signals=result.signals)
    return result


def _parse_master_payload(raw: Any) -> MasterResult:
    if not isinstance(raw, dict):
        return MasterResult(reply="")

    reply = str(raw.get("reply") or "").strip()
    signals_raw = raw.get("signals") if isinstance(raw.get("signals"), dict) else {}
    signals: dict[str, list[PictureSignal]] = {}
    for bucket in _SIGNAL_BUCKETS:
        items = signals_raw.get(bucket) if isinstance(signals_raw, dict) else []
        signals[bucket] = _parse_signal_items(items)
    return MasterResult(reply=reply, signals=signals)


def _parse_signal_items(items: Any) -> list[PictureSignal]:
    if not isinstance(items, list):
        return []
    parsed: list[PictureSignal] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        field_name = str(item.get("field") or "").strip()
        evidence = str(item.get("evidence") or "").strip()
        if not field_name:
            continue
        parsed.append(
            PictureSignal(
                field=field_name,
                value=item.get("value"),
                evidence=evidence,
            )
        )
    return parsed


def _fallback_reply(gap_hint: str) -> str:
    hint = str(gap_hint or "").strip()
    if hint:
        return hint
    return "我刚才没太理解。你可以直接说说现在的 408 基础、每天能学多久，或者准备哪年考。"


def serialize_signals(signals: dict[str, list[PictureSignal]]) -> dict[str, list[dict[str, Any]]]:
    return {
        bucket: [
            {"field": item.field, "value": item.value, "evidence": item.evidence}
            for item in signals.get(bucket, [])
        ]
        for bucket in _SIGNAL_BUCKETS
    }
