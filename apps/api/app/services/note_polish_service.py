"""笔记片段 AI 润色服务。

复用与评分依据生成相同的 OpenRouter Gemini 配置，对用户选中的片段做一次轻量
润色：保留原意、不越界解释、输出纯文本。失败时降级返回原文 + `fallback=True`，
前端据此决定展示"润色失败，已插入原文"。
"""

from __future__ import annotations

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

POLISH_MAX_INPUT_CHARS = 600
POLISH_TIMEOUT_SECONDS = 30


def _system_prompt() -> str:
    return (
        "你是一名考研计算机统考 408 的辅导助教。"
        "下面的文字是学习者从题目解析中摘录到自己笔记里的片段，"
        "请在尽量保留原意和数学符号（含 LaTeX）的前提下，对表达做轻度润色，"
        "使其在笔记中更通顺、结构更清晰。"
        "要求：1) 不要做新的解释或发散；2) 不要加标题、编号或结尾寒暄；"
        "3) 长度不超过 300 个汉字；4) 只输出润色后的纯文本，不要带引号或 markdown 符号。"
    )


def _user_prompt(*, raw_text: str, point_title: str | None) -> str:
    prefix = ""
    if point_title:
        prefix = f"这段笔记所属知识点是：{point_title}。\n"
    return f"{prefix}请润色下面这段文字：\n\n{raw_text}"


def polish_snippet(*, raw_text: str, point_title: str | None) -> dict:
    text = (raw_text or "").strip()
    if not text:
        return {"polishedText": "", "fallback": True, "reason": "空输入"}

    if len(text) > POLISH_MAX_INPUT_CHARS:
        text = text[:POLISH_MAX_INPUT_CHARS]

    if not settings.rubric_generation_api_key:
        logger.warning("note polish: RUBRIC_GENERATION_API_KEY 未配置，直接返回原文。")
        return {"polishedText": text, "fallback": True, "reason": "未配置润色 API Key"}

    payload = {
        "model": settings.rubric_generation_model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": _system_prompt()},
            {"role": "user", "content": _user_prompt(raw_text=text, point_title=point_title)},
        ],
    }
    headers = {
        "Authorization": f"Bearer {settings.rubric_generation_api_key}",
        "Content-Type": "application/json",
    }

    try:
        with httpx.Client(timeout=POLISH_TIMEOUT_SECONDS) as client:
            response = client.post(
                f"{settings.rubric_generation_base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=payload,
            )
    except httpx.HTTPError as error:
        logger.warning("note polish: 请求失败 %s", error)
        return {"polishedText": text, "fallback": True, "reason": "润色请求失败"}

    if response.status_code >= 400:
        logger.warning("note polish: 上游返回 %s %s", response.status_code, response.text[:200])
        return {"polishedText": text, "fallback": True, "reason": f"润色服务返回 {response.status_code}"}

    body = response.json() if response.content else {}
    choices = body.get("choices") if isinstance(body, dict) else None
    polished = ""
    if isinstance(choices, list) and choices:
        polished = str(((choices[0] or {}).get("message") or {}).get("content") or "").strip()

    if not polished:
        return {"polishedText": text, "fallback": True, "reason": "润色结果为空"}

    return {"polishedText": polished, "fallback": False, "reason": None}
