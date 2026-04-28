"""Layer 1: Master LLM.

Master 优先保证对话自然度。它只生成回复和信号，不写库、不判断是否提交。
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings
from app.services import deepseek
from app.services.onboarding.policy import CoachingDecision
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
    user_intent: str = "casual"
    last_question_topic: str | None = None
    fallback_used: bool = False


_PROMPT_BODY: str | None = None
_SIGNAL_BUCKETS = ("mentioned", "implied", "stated")
_USER_INTENTS = {"ask_for_plan", "ask_for_diagnostic", "give_info", "deny", "casual"}
_QUESTION_TOPICS = {"sections", "time", "mode", "primary", "year", "action"}
_INTERNAL_TERMS = (
    "slot",
    "known",
    "pending",
    "gap_hint",
    "profile_beliefs",
    "commit_policy",
    "usable_for_plan",
)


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
    decision: CoachingDecision,
    dialogue_meta: dict[str, Any],
) -> list[dict[str, str]]:
    payload = {
        "picture_state": state.render_picture_state(),
        "recent_turns": recent_turns[-10:],
        "time": time_context,
        "next_action": decision.next_action,
        "conversation_goal": decision.conversation_goal,
        "avoid_topics": decision.avoid_topics,
        "dialogue_meta": dialogue_meta,
        "previous_topic": dialogue_meta.get("last_assistant_topic") if isinstance(dialogue_meta, dict) else None,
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
    decision: CoachingDecision,
    dialogue_meta: dict[str, Any],
) -> MasterResult:
    messages = _build_messages(
        state,
        recent_turns=recent_turns,
        time_context=time_context,
        decision=decision,
        dialogue_meta=dialogue_meta,
    )
    try:
        raw = await deepseek.chat_completion_json(
            messages=messages,
            timeout_seconds=settings.onboarding_dialog_llm_timeout_seconds,
            temperature=0.6,
        )
    except deepseek.DeepSeekError as exc:
        logger.warning("[onboarding] master fallback=llm_error decision=%s err=%s", decision.next_action, exc)
        return MasterResult(reply=fallback_reply_for_state(decision), fallback_used=True)

    result = _parse_master_payload(raw)
    violation = _reply_quality_violation(result.reply, recent_turns, result.last_question_topic, dialogue_meta)
    if not result.reply or violation:
        fallback_decision = _fallback_decision(decision, violation)
        reason = "empty_reply" if not result.reply else f"quality:{violation}"
        logger.warning(
            "[onboarding] master fallback=%s decision=%s->%s intent=%s topic=%s reply_len=%d raw_keys=%s",
            reason,
            decision.next_action,
            fallback_decision.next_action,
            result.user_intent,
            result.last_question_topic,
            len(result.reply or ""),
            sorted(raw.keys()) if isinstance(raw, dict) else type(raw).__name__,
        )
        return MasterResult(
            reply=fallback_reply_for_state(fallback_decision),
            signals=result.signals,
            user_intent=result.user_intent,
            last_question_topic=None if violation == "repeated_topic" else result.last_question_topic,
            fallback_used=True,
        )
    logger.warning(
        "[onboarding] master ok decision=%s intent=%s topic=%s reply_len=%d signals=%s",
        decision.next_action,
        result.user_intent,
        result.last_question_topic,
        len(result.reply),
        {bucket: len(items) for bucket, items in result.signals.items()},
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
    user_intent = _parse_user_intent(raw.get("user_intent"))
    last_question_topic = _parse_question_topic(raw.get("last_question_topic"))
    return MasterResult(
        reply=reply,
        signals=signals,
        user_intent=user_intent,
        last_question_topic=last_question_topic,
    )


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


def fallback_reply_for_state(decision: CoachingDecision) -> str:
    if decision.next_action == "generate_initial_plan":
        return "好的，先按你给的信息生成初版计划。"
    if decision.next_action == "generate_assumption_plan":
        return (
            "看起来现在不太方便给我具体信息，那我先按一组保守假设给你出一版计划："
            "四科都按 basic 起步、按一门一门攻、先主攻数据结构。等你后面有更具体的"
            "情况随时告诉我，我会帮你重新调整。"
        )
    if decision.next_action == "suggest_diagnostic":
        return "可以，先做一组 8 题诊断。"
    if decision.next_action == "confirm_pending":
        return "我先确认一下：刚才那些基础判断是否符合你的情况？"
    if decision.next_action == "ask_light_question":
        return _fallback_question(decision.focus_topic)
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


def _parse_user_intent(raw: Any) -> str:
    value = str(raw or "").strip()
    return value if value in _USER_INTENTS else "casual"


def _parse_question_topic(raw: Any) -> str | None:
    value = str(raw or "").strip()
    if value in {"", "none", "null", "None"}:
        return None
    return value if value in _QUESTION_TOPICS else None


def _reply_quality_violation(
    reply: str,
    recent_turns: list[dict[str, str]],
    last_question_topic: str | None,
    dialogue_meta: dict[str, Any],
) -> str | None:
    if _contains_internal_term(reply):
        return "internal_term"
    if _echoes_user_text(reply, recent_turns):
        return "echo"
    previous_topic = dialogue_meta.get("last_assistant_topic") if isinstance(dialogue_meta, dict) else None
    if last_question_topic is not None and last_question_topic == previous_topic:
        return "repeated_topic"
    return None


def _fallback_decision(decision: CoachingDecision, violation: str | None) -> CoachingDecision:
    if violation == "repeated_topic":
        return CoachingDecision(
            next_action="answer_only",
            focus_topic=None,
            conversation_goal="正面回应用户这一轮内容，先不追问新信息。",
            avoid_topics=decision.avoid_topics,
        )
    return decision


def _contains_internal_term(reply: str) -> bool:
    lowered = reply.lower()
    return any(term in lowered for term in _INTERNAL_TERMS)


def _echoes_user_text(reply: str, recent_turns: list[dict[str, str]]) -> bool:
    compact_reply = _compact_text(reply)
    if len(compact_reply) < 10:
        return False
    for turn in recent_turns:
        if turn.get("role") != "user":
            continue
        user_text = _compact_text(turn.get("content") or "")
        if len(user_text) < 10:
            continue
        for index in range(0, len(user_text) - 9):
            if user_text[index : index + 10] in compact_reply:
                return True
    return False


def _compact_text(text: str) -> str:
    return re.sub(r"[\s，。！？!?,.;；:：\"'“”‘’、（）()\[\]{}-]+", "", str(text or "")).lower()


def serialize_signals(signals: dict[str, list[PictureSignal]]) -> dict[str, list[dict[str, Any]]]:
    return {
        bucket: [
            {"field": item.field, "value": item.value, "evidence": item.evidence}
            for item in signals.get(bucket, [])
        ]
        for bucket in _SIGNAL_BUCKETS
    }
