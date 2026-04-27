from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.config import AGENT_ROUTER_TASK, llm_task_model, settings
from app.orchestrator.state import AgentState, RouteKind
from app.services import deepseek


ROUTER_TOOL_NAME = "route_agent_event"
ROUTER_REASON_MAX_LENGTH = 240
LOGGER = logging.getLogger(__name__)


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _truncate_optional_string(value: Any, max_length: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text[:max_length]


class RouterDecision(BaseModel):
    model_config = ConfigDict(extra="ignore")

    route_kind: RouteKind = "noop"
    target_card_type: str | None = Field(default=None, max_length=64)
    target_card_state: str | None = Field(default=None, max_length=32)
    generator_input: dict[str, Any] = Field(default_factory=dict)
    card_id: str | None = None
    chat_message: str | None = None
    reason: str | None = Field(default=None, max_length=240)

    @model_validator(mode="before")
    @classmethod
    def accept_tool_aliases(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value
        data = dict(value)
        if "route_kind" not in data:
            raw_kind = data.get("kind") or data.get("route")
            if isinstance(raw_kind, str):
                data["route_kind"] = raw_kind
        data["reason"] = _truncate_optional_string(data.get("reason"), ROUTER_REASON_MAX_LENGTH)
        data["target_card_type"] = _truncate_optional_string(data.get("target_card_type"), 64)
        data["target_card_state"] = _truncate_optional_string(data.get("target_card_state"), 32)
        return data


ROUTER_TOOL_SCHEMA: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": ROUTER_TOOL_NAME,
            "description": "Route one Agent Runtime event to the next orchestration step.",
            "parameters": {
                "type": "object",
                "required": ["route_kind"],
                "properties": {
                    "route_kind": {
                        "type": "string",
                        "enum": [
                            "chat",
                            "generate_card",
                            "update_existing_card",
                            "push_chat_message",
                            "defer",
                            "noop",
                        ],
                    },
                    "target_card_type": {"type": "string"},
                    "target_card_state": {"type": "string"},
                    "generator_input": {"type": "object"},
                    "card_id": {"type": "string"},
                    "chat_message": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
    }
]

ROUTER_TOOL_CHOICE = {"type": "function", "function": {"name": ROUTER_TOOL_NAME}}


GENERATOR_INPUT_SHAPES = (
    "generator_input shape by target:\n"
    "- wrong_book_card: due_today_count: int, total_open_count: int, recent_added_count: int. "
    "Pull values from user_context.wrong_book.*. Do NOT wrap under any sub-key.\n"
    "- concept_explanation_card: point_id: str only; concept_enricher fills the rest.\n"
    "- plan_adjustment_card: no required top-level fields.\n"
    "- plan_card: plan_id: str, valid_from: date, valid_to: date\n"
    "- question_card: context: str, mode: str, sequence_number: int, total_questions: int, "
    "question_uid: str, exam_code: str, section: str, stem: str\n"
    "- diagnostic_test: diagnostic_test_id: str, questions: list[{sequence_number: int, "
    "question_uid: str, section: str, difficulty: str, stem: str}]\n"
    "- session_summary: practice: session_id: str, correct: int, total: int, "
    "time_spent_ms: int, wrong_book_added: int; review: session_id: str, correct: int, "
    "total: int, time_spent_ms: int, mastered_added: int, new_next_review_summary: str\n"
    "- daily_retrospective: retrospective_id: str, local_date: date | str, status: str\n"
    "- self_assessment: no required top-level fields.\n"
    "When you choose target_card_type, generator_input must match that target's required field set exactly. "
    "Do not wrap fields under any extra sub-key."
)


def _router_messages(state: AgentState) -> list[dict]:
    event = state.get("event") or {}
    current_card = state.get("current_card") or {}
    user_context = state.get("user_context") or {}
    return [
        {
            "role": "system",
            "content": (
                "You are the Router node for a 408 exam learning agent. "
                "Choose exactly one next step by calling route_agent_event. "
                "Route natural conversation and coaching replies to chat; ConversationAgent will write the message. "
                "Use push_chat_message only when an exact assistant message is already provided by state. "
                "Use generate_card or update_existing_card only when trusted state/event data already provides "
                "the target card type and enough generator_input or patch data; do not invent study time, "
                "scores, answers, wrong-book counts, or card payload content. "
                "generator_input must match the target's required field set exactly at the top level. "
                "Do NOT wrap fields under any sub-key. "
                "When choosing generate_card, include a short chat_message when possible: one sentence "
                "explaining why this card appears or how to use it next. Keep it grounded in provided data; "
                "do not invent scores, counts, durations, answers, or hidden card facts. "
                "When Current card JSON is present, treat it as the active card the user is asking about; "
                "use only the visible fields in that card and do not infer facts outside it. "
                "For concept_explanation_card, generator_input only needs point_id; concept_enricher node "
                "fetches explanation_md and fills remaining fields. Use a concrete point_id already present "
                "in user_context.current_plan.point_ids when it matches the user's concept request. "
                "For wrong_book_card, copy count fields from user_context.wrong_book. "
                "Use defer when a proactive, scheduler, system, or other non-user request should wait for "
                "the current card interaction to finish. Include a short reason when deferring.\n\n"
                f"{GENERATOR_INPUT_SHAPES}"
            ),
        },
        {
            "role": "user",
            "content": (
                "Input text:\n"
                f"{state.get('input_text') or ''}\n\n"
                "Event JSON:\n"
                f"{_json_dumps(event)}\n\n"
                "Current card JSON:\n"
                f"{_json_dumps(current_card)}\n\n"
                "User context JSON:\n"
                f"{_json_dumps(user_context)}\n\n"
                "Available target card types: plan_card, question_card, diagnostic_test, "
                "session_summary, concept_explanation_card, wrong_book_card, plan_adjustment_card, "
                "daily_retrospective, self_assessment."
            ),
        },
    ]


def _decision_update(decision: RouterDecision) -> dict[str, Any]:
    update: dict[str, Any] = {
        "route_kind": decision.route_kind,
        "route": decision.model_dump(mode="json", exclude_none=True),
    }
    if decision.target_card_type:
        update["target_card_type"] = decision.target_card_type
    if decision.target_card_state:
        update["target_card_state"] = decision.target_card_state
    if decision.generator_input:
        update["generator_input"] = decision.generator_input
    if decision.card_id:
        update["card_id"] = decision.card_id
    if decision.chat_message:
        update["chat_message"] = decision.chat_message
    if decision.route_kind == "defer":
        reason = str(decision.reason or "wait_current_interaction").strip()
        update["deferred_reason"] = f"router:{reason or 'wait_current_interaction'}"
    return update


def _decision_from_state(state: AgentState) -> RouterDecision | None:
    route = state.get("route")
    if isinstance(route, dict):
        return RouterDecision.model_validate(route)
    if isinstance(route, str) and route:
        return RouterDecision(route_kind=route)
    if state.get("target_card_type"):
        return RouterDecision(
            route_kind="generate_card",
            target_card_type=str(state["target_card_type"]),
            target_card_state=state.get("target_card_state"),
            generator_input=state.get("generator_input") or {},
            chat_message=str(state["chat_message"]) if state.get("chat_message") else None,
        )
    if state.get("card_patch"):
        return RouterDecision(route_kind="update_existing_card", card_id=state.get("card_id"))
    if state.get("chat_message"):
        return RouterDecision(route_kind="push_chat_message", chat_message=str(state["chat_message"]))
    return None


async def route_with_llm(state: AgentState) -> RouterDecision:
    raw = await deepseek.chat_completion_json(
        messages=_router_messages(state),
        timeout_seconds=int(settings.llm_plan_timeout_seconds),
        temperature=0.0,
        model=llm_task_model(AGENT_ROUTER_TASK),
        tools=ROUTER_TOOL_SCHEMA,
        tool_choice=ROUTER_TOOL_CHOICE,
        response_format=None,
        task=AGENT_ROUTER_TASK,
    )
    return RouterDecision.model_validate(raw)


def _run_route_with_llm(state: AgentState) -> RouterDecision:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(route_with_llm(state))
    raise deepseek.DeepSeekError("event_loop_running", "Router sync node cannot run inside an active event loop")


def router_node(state: AgentState) -> dict[str, Any]:
    deterministic = _decision_from_state(state)
    if deterministic is not None:
        return _decision_update(deterministic)
    if not str(state.get("input_text") or "").strip():
        return _decision_update(RouterDecision(route_kind="noop"))
    try:
        return _decision_update(_run_route_with_llm(state))
    except Exception as exc:
        LOGGER.warning(
            "router_llm_fallback user_id=%s error=%s",
            state.get("user_id"),
            exc,
        )
        return _decision_update(
            RouterDecision(route_kind="chat", reason=f"router_llm_error:{type(exc).__name__}")
        )
