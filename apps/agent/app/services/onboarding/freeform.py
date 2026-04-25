"""LLM #3：FREEFORM ESCAPE 子流程。用户在 onboarding 中段问真问题时回答 + 引回主线。

设计：B+ §6。temperature=0.4，输出 {"reply": "..."} JSON。
失败兜底返回简短模板回答。
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.core.config import settings
from app.services import deepseek
from app.services.onboarding.prompt_loader import load_prompt
from app.services.onboarding.stage import OnboardingStage

logger = logging.getLogger(__name__)


_PROMPT_BODY: str | None = None


def _get_prompt() -> str:
    global _PROMPT_BODY
    if _PROMPT_BODY is None:
        _meta, body = load_prompt("freeform.md")
        _PROMPT_BODY = body
    return _PROMPT_BODY


_STAGE_TOPIC = {
    OnboardingStage.WELCOME: "聊聊你各科的基础",
    OnboardingStage.COLLECT_SECTIONS: "你四门课各自学到什么程度",
    OnboardingStage.COLLECT_TIME: "工作日和周末每天大概能学多久",
    OnboardingStage.COLLECT_MODE: "节奏想一门一门攻还是几门同时推",
    OnboardingStage.COLLECT_YEAR: "打算哪年考",
    OnboardingStage.READY: "要做诊断还是直接看计划",
}


def _stage_topic(stage: OnboardingStage) -> str:
    return _STAGE_TOPIC.get(stage, "继续建档")


def _build_messages(stage: OnboardingStage, user_text: str, time_context: dict) -> list[dict]:
    payload = {
        "stage_topic": _stage_topic(stage),
        "user_text": user_text,
        "time": time_context,
    }
    user_message = json.dumps(payload, ensure_ascii=False)
    user_message = user_message + '\n\n请输出严格 JSON：{"reply": "..."}'
    return [
        {"role": "system", "content": _get_prompt()},
        {"role": "user", "content": user_message},
    ]


async def call_freeform_llm(
    stage: OnboardingStage, user_text: str, *, time_context: dict
) -> str:
    """调 DeepSeek 处理 meta-question。失败 → 模板回答。"""
    messages = _build_messages(stage, user_text, time_context)
    try:
        raw: Any = await deepseek.chat_completion_json(
            messages=messages,
            timeout_seconds=settings.onboarding_dialog_llm_timeout_seconds,
            temperature=0.4,
        )
    except deepseek.DeepSeekError as exc:
        logger.warning("onboarding freeform LLM failed: %s", exc)
        return _template_freeform_reply(stage)

    if not isinstance(raw, dict):
        return _template_freeform_reply(stage)
    text = str(raw.get("reply") or "").strip()
    if not text:
        return _template_freeform_reply(stage)
    return text


def _template_freeform_reply(stage: OnboardingStage) -> str:
    return f"这个问题等计划出来再细聊。咱们先把 {_stage_topic(stage)} 定下吧。"
