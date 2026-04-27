"""Layer 1: Master LLM.

Master 优先保证对话自然度。它只生成回复和信号，不写库、不判断是否提交。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

from app.cards.self_assessment import SECTIONS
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
    fallback_used: bool = False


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
        return MasterResult(reply=fallback_reply_for_state(state), fallback_used=True)

    result = _parse_master_payload(raw)
    if not result.reply:
        return MasterResult(
            reply=fallback_reply_for_state(state),
            signals=result.signals,
            fallback_used=True,
        )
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


def fallback_reply_for_state(state: OnboardingState) -> str:
    if state.pending_proposals:
        return "我先确认一下：刚才那些基础判断是否符合你的情况？如果不准，也可以直接改。"

    missing_sections = state.missing_sections()
    if len(missing_sections) == len(SECTIONS):
        return "先确认一下四科基础：数据结构、计组、操作系统和计网，大概是零基础、基础薄、学过有印象，还是比较熟？"
    if missing_sections:
        return f"{_section_names(missing_sections)}这几科我还差一点基础信息，可以简单说零基础、基础薄、学过有印象，或比较熟。"

    missing_profile = state.missing_profile()
    if "daily_minutes_weekday" in missing_profile or "daily_minutes_weekend" in missing_profile:
        return "四科基础我先记下了。再说说时间：工作日和周末每天大概能学多久？"
    if "learning_mode" in missing_profile:
        return "时间我先记下了。接下来你更想一门一门攻，还是几门同时推进？"
    if "primary_subject" in missing_profile:
        return "如果一门一门攻，你想先主攻哪一科？"
    if "exam_year" in missing_profile:
        return "还差目标年份：你准备哪一年考？"
    return "信息差不多了。你想先做一组 8 题诊断，还是直接看一个初版计划？"


def _section_names(sections: list[str]) -> str:
    names = {
        "DS": "数据结构",
        "CO": "计组",
        "OS": "操作系统",
        "CN": "计网",
    }
    return "、".join(names.get(section, section) for section in sections)


def serialize_signals(signals: dict[str, list[PictureSignal]]) -> dict[str, list[dict[str, Any]]]:
    return {
        bucket: [
            {"field": item.field, "value": item.value, "evidence": item.evidence}
            for item in signals.get(bucket, [])
        ]
        for bucket in _SIGNAL_BUCKETS
    }
