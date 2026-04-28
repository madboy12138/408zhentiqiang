"""Layer 1 (unified): Picture Model master.

单次 tool-calling LLM 调用，由 LLM 同时选 next_action 并写自然语言回复。
取代旧的 master JSON 输出 + 独立 decide_next_action 两段式：旧链路里 master
只产 reply + signals，policy 单独决定 action，常出现 reply 与 action 不匹配
（如 reply 已答应生成计划，policy 却改成 ask_light_question）。

新链路：harvest → guard → master(unified)，master 看到的是 post-harvest 的
最新画像，由 enum-constrained tool args 同时输出 (action, reply)。runner 只
做轻量 post-validation 兜底。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from app.core.config import settings
from app.services import deepseek
from app.services.onboarding.prompt_loader import load_prompt
from app.services.onboarding.state import OnboardingState

logger = logging.getLogger(__name__)


NEXT_ACTIONS = (
    "answer_only",
    "ask_light_question",
    "confirm_pending",
    "generate_initial_plan",
    "generate_assumption_plan",
    "suggest_diagnostic",
)
FOCUS_TOPICS = ("sections", "time", "mode", "primary", "year", "action")
USER_INTENTS = ("ask_for_plan", "ask_for_diagnostic", "give_info", "deny", "casual")


@dataclass(frozen=True)
class MasterResult:
    next_action: str
    reply: str
    focus_topic: str | None = None
    target_field: str | None = None
    user_intent: str = "casual"
    last_question_topic: str | None = None
    fallback_used: bool = False


_PROMPT_BODY: str | None = None
_TOOL_NAME = "decide_and_reply"
_MASTER_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": _TOOL_NAME,
        "description": (
            "选择本轮 coaching action 并写好给用户看的中文回复。"
            "action 必须落在 enum 内；reply_text 不能 echo 用户原话，"
            "不能暴露内部词 slot/known/pending/gap_hint/profile_beliefs。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "next_action": {
                    "type": "string",
                    "enum": list(NEXT_ACTIONS),
                    "description": (
                        "answer_only: 用户没给关键信息或在寒暄；只自然回应不追问。"
                        "ask_light_question: 状态有缺失字段；自然回应后只补一个轻问题。"
                        "confirm_pending: 上一轮 harvest 已留 pending 字段；自然询问是否符合用户情况。"
                        "generate_initial_plan: plan_ready=true 且用户希望直接出计划。"
                        "generate_assumption_plan: 用户长时间不给信息或拒绝合作；按一组保守假设兜底出计划。"
                        "suggest_diagnostic: plan_ready=true 且用户希望先做诊断。"
                    ),
                },
                "reply_text": {
                    "type": "string",
                    "description": (
                        "给用户看的中文回复，不超过两段。"
                        "action=generate_initial_plan / generate_assumption_plan / suggest_diagnostic 时，"
                        "reply 里要明确说接下来要生成计划或开始诊断；"
                        "action=ask_light_question 时，reply 末尾只追问一个轻问题；"
                        "action=confirm_pending 时，自然询问 pending 字段是否符合用户情况；"
                        "action=answer_only 时，正面回应用户这一轮但不追问新信息。"
                    ),
                },
                "focus_topic": {
                    "type": "string",
                    "enum": list(FOCUS_TOPICS),
                    "description": (
                        "next_action=ask_light_question 时必填，标记本轮追问的话题。"
                        "不能选 avoid_topics 列表里的话题。"
                        "其它 action 留空字符串。"
                    ),
                },
                "target_field": {
                    "type": "string",
                    "description": (
                        "next_action=confirm_pending 时填要确认的字段名，"
                        "如 sections.DS / exam_year / daily_minutes_weekday。"
                        "其它 action 留空字符串。"
                    ),
                },
                "user_intent": {
                    "type": "string",
                    "enum": list(USER_INTENTS),
                    "description": (
                        "用户这一轮真实意图。ask_for_plan: 明确要计划；"
                        "ask_for_diagnostic: 要做诊断；give_info: 提供备考信息；"
                        "deny: 否认/纠正；casual: 寒暄或含糊。"
                    ),
                },
            },
            "required": ["next_action", "reply_text", "user_intent"],
        },
    },
}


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
    dialogue_meta: dict[str, Any],
    avoid_topics: list[str],
    pending_field: str | None,
    plan_ready: bool,
) -> list[dict[str, str]]:
    payload = {
        "picture_state": state.render_picture_state(),
        "recent_turns": recent_turns[-10:],
        "time": time_context,
        "dialogue_meta": dialogue_meta,
        "previous_topic": dialogue_meta.get("last_assistant_topic") if isinstance(dialogue_meta, dict) else None,
        "avoid_topics": avoid_topics,
        "pending_field": pending_field,
        "plan_ready": plan_ready,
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
    dialogue_meta: dict[str, Any],
    avoid_topics: list[str],
    pending_field: str | None,
    plan_ready: bool,
) -> MasterResult:
    messages = _build_messages(
        state,
        recent_turns=recent_turns,
        time_context=time_context,
        dialogue_meta=dialogue_meta,
        avoid_topics=avoid_topics,
        pending_field=pending_field,
        plan_ready=plan_ready,
    )
    try:
        tool_call = await deepseek.request_tool_completion(
            messages=messages,
            tools=[_MASTER_TOOL],
            tool_choice={"type": "function", "function": {"name": _TOOL_NAME}},
            timeout_seconds=settings.onboarding_dialog_llm_timeout_seconds,
            temperature=0.4,
        )
    except deepseek.DeepSeekError as exc:
        logger.warning("[onboarding] master fallback=llm_error err=%s", exc)
        return MasterResult(
            next_action="answer_only",
            reply=fallback_reply_for_action("answer_only"),
            fallback_used=True,
        )

    args = tool_call.arguments if isinstance(tool_call.arguments, dict) else {}
    result = _parse_arguments(args)
    logger.warning(
        "[onboarding] master ok action=%s focus=%s target=%s intent=%s reply_len=%d",
        result.next_action,
        result.focus_topic,
        result.target_field,
        result.user_intent,
        len(result.reply),
    )
    return result


def _parse_arguments(args: dict[str, Any]) -> MasterResult:
    next_action = str(args.get("next_action") or "").strip()
    if next_action not in NEXT_ACTIONS:
        next_action = "answer_only"

    reply_text = str(args.get("reply_text") or "").strip()
    if not reply_text:
        return MasterResult(
            next_action="answer_only",
            reply=fallback_reply_for_action("answer_only"),
            fallback_used=True,
        )

    focus_topic_raw = str(args.get("focus_topic") or "").strip()
    focus_topic: str | None = focus_topic_raw if focus_topic_raw in FOCUS_TOPICS else None

    target_field_raw = str(args.get("target_field") or "").strip()
    target_field: str | None = target_field_raw or None

    user_intent_raw = str(args.get("user_intent") or "").strip()
    user_intent = user_intent_raw if user_intent_raw in USER_INTENTS else "casual"

    last_question_topic: str | None = None
    if next_action == "ask_light_question":
        last_question_topic = focus_topic
    elif next_action == "confirm_pending":
        last_question_topic = _topic_for_field(target_field)

    return MasterResult(
        next_action=next_action,
        reply=reply_text,
        focus_topic=focus_topic,
        target_field=target_field,
        user_intent=user_intent,
        last_question_topic=last_question_topic,
    )


def _topic_for_field(field_name: str | None) -> str | None:
    if not field_name:
        return None
    if field_name.startswith("sections."):
        return "sections"
    if field_name in {"daily_minutes_weekday", "daily_minutes_weekend"}:
        return "time"
    if field_name == "learning_mode":
        return "mode"
    if field_name == "primary_subject":
        return "primary"
    if field_name == "exam_year":
        return "year"
    return None


def fallback_reply_for_action(next_action: str, focus_topic: str | None = None) -> str:
    if next_action == "generate_initial_plan":
        return "好的，先按你给的信息生成初版计划。"
    if next_action == "generate_assumption_plan":
        return (
            "看起来现在不太方便给我具体信息，那我先按一组保守假设给你出一版计划："
            "四科都按 basic 起步、按一门一门攻、先主攻数据结构。等你后面有更具体的"
            "情况随时告诉我，我会帮你重新调整。"
        )
    if next_action == "suggest_diagnostic":
        return "可以，先做一组 8 题诊断。"
    if next_action == "confirm_pending":
        return "我先确认一下：刚才那些基础判断是否符合你的情况？"
    if next_action == "ask_light_question":
        return _fallback_question(focus_topic)
    return "明白。"


def _fallback_question(focus_topic: str | None) -> str:
    if focus_topic == "sections":
        return "先聊聊四科基础？数据结构 / 计组 / 操作系统 / 计网，大概是零基础、薄弱、有印象，还是熟？"
    if focus_topic == "time":
        return "再说说时间：工作日和周末每天大概能学多久？"
    if focus_topic == "mode":
        return "学习节奏上，你更想一门一门攻，还是几门同时推进？"
    if focus_topic == "primary":
        return "如果一门一门攻，你想先主攻哪一科？"
    if focus_topic == "year":
        return "还差目标年份：你准备哪一年考？"
    if focus_topic == "action":
        return "信息差不多了，你想先做一组 8 题诊断，还是直接看初版计划？"
    return "明白。"
