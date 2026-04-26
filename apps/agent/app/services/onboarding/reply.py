"""LLM #2：提问者。state + transition → 自然语言 reply_text。

设计：B+ §5。temperature=0.4，纯文本输出。
失败兜底走模板 reply（compose_template_reply），保证用户始终收到回复。
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.core.config import settings
from app.services import deepseek
from app.services.onboarding.prompt_loader import load_prompt
from app.services.onboarding.rules import StateTransition
from app.services.onboarding.stage import (
    LEVEL_DESCRIPTION,
    MODE_DESCRIPTION,
    OnboardingStage,
    SECTION_ORDER,
)
from app.services.onboarding.state import OnboardingState


logger = logging.getLogger(__name__)


_PROMPT_BODY: str | None = None


def _get_prompt() -> str:
    global _PROMPT_BODY
    if _PROMPT_BODY is None:
        _meta, body = load_prompt("reply.md")
        _PROMPT_BODY = body
    return _PROMPT_BODY


_SECTION_DISPLAY = {"DS": "数据结构", "CO": "计算机组成", "OS": "操作系统", "CN": "计算机网络"}


def _humanize_section(section: str) -> str:
    return _SECTION_DISPLAY.get(section, section)


def _humanize_level(level: str | None) -> str:
    return LEVEL_DESCRIPTION.get(level or "", "")


def _humanize_mode(mode: str | None, primary: str | None = None) -> str:
    if mode == "sequential":
        primary_text = _humanize_section(primary) if primary else ""
        if primary_text:
            return f"一门一门攻，先攻 {primary_text}"
        return "一门一门攻"
    if mode == "parallel":
        return "几门同时推进"
    return ""


def _humanize_minutes(minutes: int | None) -> str:
    if minutes is None:
        return ""
    hours = minutes / 60
    if hours == int(hours):
        return f"{int(hours)} 小时"
    return f"{hours:.1f} 小时"


def _humanize_committed(state: OnboardingState, transition: StateTransition) -> str:
    """把 state + 本轮 commit + auto_filled 拼成日常语描述（仅供 LLM 参考）。"""
    sections_after = dict(state.sections)
    sections_after.update(transition.committed.get("sections") or {})
    sections_after.update(transition.auto_filled.get("sections") or {})

    section_parts = []
    for section in SECTION_ORDER:
        level = sections_after.get(section)
        if level is None:
            continue
        section_parts.append(f"{_humanize_section(section)}{_humanize_level(level)}")

    profile_after = {
        "daily_minutes_weekday": state.daily_minutes_weekday,
        "daily_minutes_weekend": state.daily_minutes_weekend,
        "learning_mode": state.learning_mode,
        "primary_subject": state.primary_subject,
        "exam_year": state.exam_year,
    }
    profile_after.update(transition.committed.get("profile") or {})
    profile_after.update(transition.auto_filled.get("profile") or {})

    profile_parts: list[str] = []
    if profile_after.get("daily_minutes_weekday") is not None:
        profile_parts.append(f"工作日 {_humanize_minutes(profile_after['daily_minutes_weekday'])}")
    if profile_after.get("daily_minutes_weekend") is not None:
        profile_parts.append(f"周末 {_humanize_minutes(profile_after['daily_minutes_weekend'])}")
    if profile_after.get("learning_mode") is not None:
        profile_parts.append(_humanize_mode(profile_after["learning_mode"], profile_after.get("primary_subject")))
    if profile_after.get("exam_year") is not None:
        profile_parts.append(f"{profile_after['exam_year']} 年考")

    parts = section_parts + profile_parts
    return "、".join(parts) if parts else "（暂无）"


def _humanize_this_turn(transition: StateTransition) -> dict:
    """本轮发生的变化，结构化给 LLM 看（不直接呈现）。"""
    return {
        "intent": transition.intent,
        "committed": transition.committed,
        "auto_filled": transition.auto_filled,
        "auto_filled_reasons": transition.auto_filled_reasons,
        "rejected": transition.rejected,
        "recurring_rejected": transition.recurring_rejected,
        "updates": transition.updates,
        "next_stage": transition.next_stage.value,
    }


def _build_messages(
    state: OnboardingState,
    transition: StateTransition,
    user_text: str,
    time_context: dict,
) -> list[dict]:
    payload = {
        "current_stage": state.current_stage.value,
        "next_stage": transition.next_stage.value,
        "committed_summary_human": _humanize_committed(state, transition),
        "this_turn": _humanize_this_turn(transition),
        "user_text": user_text,
        "time": time_context,
    }
    user_message = json.dumps(payload, ensure_ascii=False)
    return [
        {"role": "system", "content": _get_prompt()},
        {"role": "user", "content": user_message},
    ]


async def call_reply_llm(
    state: OnboardingState,
    transition: StateTransition,
    user_text: str,
    *,
    time_context: dict,
) -> str:
    """调 DeepSeek 生成 reply_text。失败 → compose_template_reply 兜底。

    使用 json mode 包装一层 {"reply": "..."}，复用现有 chat_completion_json。
    """
    messages = _build_messages(state, transition, user_text, time_context)
    try:
        raw = await deepseek.chat_completion_json(
            messages=messages,
            timeout_seconds=settings.onboarding_dialog_llm_timeout_seconds,
            temperature=0.4,
        )
    except deepseek.DeepSeekError as exc:
        logger.warning("onboarding reply LLM failed: %s; falling back to template", exc)
        return compose_template_reply(state, transition)

    if not isinstance(raw, dict):
        return compose_template_reply(state, transition)
    text = str(raw.get("reply") or "").strip()
    if not text:
        return compose_template_reply(state, transition)
    return text


# ---------- 模板 reply 兜底 ----------


def _humanize_section_update(section: str, old: str, new: str) -> str:
    sec = _humanize_section(section)
    old_h = _humanize_level(old) or old
    new_h = _humanize_level(new) or new
    return f"{sec} 程度从'{old_h}'改成'{new_h}'"


def _humanize_profile_update(field_name: str, old: Any, new: Any) -> str:
    if field_name == "daily_minutes_weekday":
        return f"工作日时间从 {_humanize_minutes(old)}改成 {_humanize_minutes(new)}"
    if field_name == "daily_minutes_weekend":
        return f"周末时间从 {_humanize_minutes(old)}改成 {_humanize_minutes(new)}"
    if field_name == "learning_mode":
        return f"节奏从'{_humanize_mode(old)}'改成'{_humanize_mode(new)}'"
    if field_name == "primary_subject":
        return f"主攻科目从 {_humanize_section(old)} 改成 {_humanize_section(new)}"
    if field_name == "exam_year":
        return f"考研年份从 {old} 年改成 {new} 年"
    return ""


def compose_template_reply(state: OnboardingState, transition: StateTransition) -> str:
    """LLM 失败时的 fallback。基于 transition 拼一个能用的回复。"""
    next_stage = transition.next_stage
    auto_filled = transition.auto_filled or {}
    rejected = transition.rejected or []
    updates = transition.updates or {}
    recurring = set(transition.recurring_rejected or [])

    parts: list[str] = []

    if rejected:
        for fname, hint in rejected:
            is_recurring = fname in recurring
            if fname in ("daily_minutes_weekday", "daily_minutes_weekend"):
                if is_recurring:
                    parts.append("刚才提过一天 1-12 小时之间比较合理，这次还是越界了。再想想？")
                else:
                    parts.append("学习时间不太合理（一天 1-12 小时之间比较常见），重新说一下吧。")
                break
            if fname == "exam_year":
                if is_recurring:
                    parts.append("年份这事儿我刚才说过——近两三届里挑一年才赶得上。")
                else:
                    parts.append("考研年份请在最近两三届里挑一年（比如 2027）。")
                break

    if updates:
        update_bits: list[str] = []
        for section, value in (updates.get("sections") or {}).items():
            old, new = value
            update_bits.append(_humanize_section_update(section, old, new))
        for fname, value in (updates.get("profile") or {}).items():
            old, new = value
            sentence = _humanize_profile_update(fname, old, new)
            if sentence:
                update_bits.append(sentence)
        if update_bits:
            parts.append("好，" + "、".join(update_bits) + "。")

    if auto_filled:
        sections = auto_filled.get("sections") or {}
        profile = auto_filled.get("profile") or {}
        bits: list[str] = []
        if sections:
            sec_text = "、".join(_humanize_section(s) for s in sections)
            bits.append(f"{sec_text} 暂按零基础")
        if "daily_minutes_weekday" in profile:
            bits.append(f"工作日 {_humanize_minutes(profile['daily_minutes_weekday'])}")
        if "daily_minutes_weekend" in profile:
            bits.append(f"周末 {_humanize_minutes(profile['daily_minutes_weekend'])}")
        if "learning_mode" in profile:
            bits.append(_humanize_mode(profile["learning_mode"], profile.get("primary_subject")))
        if "exam_year" in profile:
            bits.append(f"{profile['exam_year']} 年考")
        if bits:
            parts.append("我先帮你按这个填了：" + "、".join(bits) + "。\n想改告诉我哦～")

    if next_stage == OnboardingStage.DONE_DIAGNOSTIC:
        parts.append("好的，开始 8 题诊断！")
    elif next_stage == OnboardingStage.DONE_PLAN:
        parts.append("好的，正在为你生成计划...")
    elif next_stage == OnboardingStage.READY:
        parts.append("建档完成！要先做 8 题诊断（约 3 分钟），还是直接看大致计划？")
    elif next_stage == OnboardingStage.COLLECT_SECTIONS:
        parts.append("先聊聊你各科的基础——四门课分别学到什么程度了？")
    elif next_stage == OnboardingStage.COLLECT_TIME:
        parts.append("工作日和周末每天大概能学多久？")
    elif next_stage == OnboardingStage.COLLECT_MODE:
        parts.append("学习节奏想一门一门攻，还是几门同时推进？")
    elif next_stage == OnboardingStage.COLLECT_YEAR:
        parts.append("打算哪年考？")

    if not parts:
        parts.append("我没太听懂，能再说一遍吗？")
    return "\n\n".join(parts)
