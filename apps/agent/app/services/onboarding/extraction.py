"""LLM #1：抽取器。自由文本 → ExtractionResult。

设计：B+ §4。temperature=0，response_format=json_object。
失败兜底返回 ExtractionResult.empty()，不抛异常。
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.core.config import settings
from app.services import deepseek
from app.services.onboarding.prompt_loader import load_prompt
from app.services.onboarding.rules import ExtractionResult
from app.services.onboarding.state import OnboardingState

logger = logging.getLogger(__name__)


_PROMPT_BODY: str | None = None


def _get_prompt() -> str:
    global _PROMPT_BODY
    if _PROMPT_BODY is None:
        _meta, body = load_prompt("extraction.md")
        _PROMPT_BODY = body
    return _PROMPT_BODY


def _build_messages(state: OnboardingState, user_text: str, time_context: dict) -> list[dict]:
    payload = {
        "text": user_text,
        "state": state.to_summary_dict(),
        "time": time_context,
    }
    user_payload = json.dumps(payload, ensure_ascii=False)
    return [
        {"role": "system", "content": _get_prompt()},
        {"role": "user", "content": user_payload},
    ]


async def call_extraction_llm(
    state: OnboardingState, user_text: str, *, time_context: dict
) -> ExtractionResult:
    """调 DeepSeek 抽字段。失败 → 返回 empty()，让上层走 fallback。"""
    messages = _build_messages(state, user_text, time_context)
    try:
        raw = await deepseek.chat_completion_json(
            messages=messages,
            timeout_seconds=settings.onboarding_dialog_llm_timeout_seconds,
            temperature=0.0,
        )
    except deepseek.DeepSeekError as exc:
        logger.warning("onboarding extraction LLM failed: %s", exc)
        return ExtractionResult.empty()

    return _parse_extraction_payload(raw)


def _parse_extraction_payload(raw: Any) -> ExtractionResult:
    if not isinstance(raw, dict):
        return ExtractionResult.empty()

    fields = raw.get("fields") if isinstance(raw.get("fields"), dict) else {}
    intent = str(raw.get("intent") or "none").strip()

    flags_raw = raw.get("ambiguity_flags") or []
    if isinstance(flags_raw, list):
        flags = [str(f).strip() for f in flags_raw if isinstance(f, str)]
    else:
        flags = []

    rejected_raw = raw.get("rejected_field_names") or []
    if isinstance(rejected_raw, list):
        rejected = [str(f).strip() for f in rejected_raw if isinstance(f, str)]
    else:
        rejected = []

    return ExtractionResult(
        fields=fields,
        intent=intent,
        ambiguity_flags=flags,
        rejected_field_names=rejected,
    )
