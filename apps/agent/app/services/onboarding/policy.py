"""Deterministic coaching policy for onboarding turns."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.cards.self_assessment import SECTIONS
from app.services.onboarding.state import (
    PLAN_REQUIRED_FACT_SOURCES,
    OnboardingState,
    ProfileBelief,
    is_ready_for_initial_plan,
    parse_dialogue_meta,
)


NEXT_ACTIONS = {
    "answer_only",
    "ask_light_question",
    "confirm_pending",
    "generate_initial_plan",
    "generate_assumption_plan",
    "suggest_diagnostic",
}
ASSUMPTION_STREAK_THRESHOLD = 1
FOCUS_TOPICS = {"sections", "time", "mode", "primary", "year", "action"}
USER_INTENTS = {"ask_for_plan", "ask_for_diagnostic", "give_info", "deny", "casual"}


@dataclass(frozen=True)
class CoachingDecision:
    next_action: str
    focus_topic: str | None
    conversation_goal: str
    avoid_topics: list[str]


def decide_next_action(
    state: OnboardingState,
    *,
    dialogue_meta: dict[str, Any] | None,
    last_round_progress: dict[str, bool] | None = None,
    user_intent: str,
    latest_user_text: str,
) -> CoachingDecision:
    """Choose the next coaching action without calling an LLM."""

    del latest_user_text
    meta = parse_dialogue_meta(dialogue_meta)
    avoid_topics = _avoid_topics(meta, last_round_progress)
    intent = user_intent if user_intent in USER_INTENTS else "casual"

    if intent == "ask_for_plan":
        if _ready_for_requested_action(state):
            return _decision("generate_initial_plan", None, avoid_topics)
        return _decision("generate_assumption_plan", None, avoid_topics)

    if intent == "ask_for_diagnostic" and _ready_for_requested_action(state):
        return _decision("suggest_diagnostic", None, avoid_topics)

    if state.pending_proposals:
        return _decision(
            "confirm_pending",
            _topic_for_field(next(iter(state.pending_proposals))),
            avoid_topics,
        )

    streak = int(meta.get("no_progress_streak") or 0)
    if streak >= ASSUMPTION_STREAK_THRESHOLD and not _ready_for_requested_action(state):
        return _decision("generate_assumption_plan", None, avoid_topics)
    if streak >= ASSUMPTION_STREAK_THRESHOLD and _ready_for_requested_action(state):
        return _decision("generate_initial_plan", None, avoid_topics)

    if intent == "deny":
        return _decision("answer_only", None, avoid_topics)

    for topic in _missing_topics_by_priority(state):
        if topic not in avoid_topics:
            return _decision("ask_light_question", topic, avoid_topics)

    if _ready_for_requested_action(state) and "action" not in avoid_topics:
        return _decision("ask_light_question", "action", avoid_topics)

    return _decision("answer_only", None, avoid_topics)


def _avoid_topics(meta: dict[str, Any], last_round_progress: dict[str, bool] | None) -> list[str]:
    if last_round_progress is None:
        return []
    last_topic = str(meta.get("last_assistant_topic") or "").strip()
    if last_topic in FOCUS_TOPICS and not bool(last_round_progress.get(last_topic)):
        return [last_topic]
    return []


def _ready_for_requested_action(state: OnboardingState) -> bool:
    if is_ready_for_initial_plan(state):
        return True
    return _has_required_hard_facts(state)


def _has_required_hard_facts(state: OnboardingState) -> bool:
    for section in SECTIONS:
        if _missing_required_fact(state.beliefs.get(f"sections.{section}")):
            return False
    if _missing_required_fact(state.beliefs.get("exam_year")):
        return False
    return True


def _missing_topics_by_priority(state: OnboardingState) -> list[str]:
    missing: list[str] = []
    if any(_missing_required_fact(state.beliefs.get(f"sections.{section}")) for section in SECTIONS):
        missing.append("sections")
    if _missing_required_fact(state.beliefs.get("exam_year")):
        missing.append("year")
    if _missing_optional_fact(state.beliefs.get("daily_minutes_weekday")) or _missing_optional_fact(
        state.beliefs.get("daily_minutes_weekend")
    ):
        missing.append("time")
    learning_mode = state.beliefs.get("learning_mode")
    if _missing_optional_fact(learning_mode):
        missing.append("mode")
    elif learning_mode is not None and learning_mode.value == "sequential":
        if _missing_optional_fact(state.beliefs.get("primary_subject")):
            missing.append("primary")
    return missing


def _missing_required_fact(belief: ProfileBelief | None) -> bool:
    if belief is None:
        return True
    if belief.source not in PLAN_REQUIRED_FACT_SOURCES:
        return True
    return not belief.usable_for_plan


def _missing_optional_fact(belief: ProfileBelief | None) -> bool:
    return belief is None or not belief.usable_for_plan


def _topic_for_field(field_name: str) -> str | None:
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


def _decision(next_action: str, focus_topic: str | None, avoid_topics: list[str]) -> CoachingDecision:
    return CoachingDecision(
        next_action=next_action,
        focus_topic=focus_topic,
        conversation_goal=_conversation_goal(next_action, focus_topic),
        avoid_topics=list(avoid_topics),
    )


def _conversation_goal(next_action: str, focus_topic: str | None) -> str:
    if next_action == "generate_initial_plan":
        return "正面回应用户要计划的请求，说明将基于已有信息生成初版计划。"
    if next_action == "generate_assumption_plan":
        return "用户长时间没给关键信息，先按一组保守假设生成兜底计划，明确告诉用户这是假设、随时可调整。"
    if next_action == "suggest_diagnostic":
        return "正面回应用户要诊断的请求，说明先开始一组 8 题诊断。"
    if next_action == "confirm_pending":
        return "自然确认前面那条还不确定的基础判断是否符合用户情况。"
    if next_action == "answer_only":
        return "正面回应用户这一轮内容，先不追问新信息。"
    if next_action == "ask_light_question":
        topic_goal = {
            "sections": "四科基础",
            "time": "工作日和周末学习时间",
            "mode": "学习节奏",
            "primary": "主攻科目",
            "year": "目标考试年份",
            "action": "下一步是诊断还是初版计划",
        }.get(focus_topic or "", "下一步信息")
        return f"自然回应后，只补一个关于{topic_goal}的轻问题。"
    return "正面回应用户这一轮内容。"
