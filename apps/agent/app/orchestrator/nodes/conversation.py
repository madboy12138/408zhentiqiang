from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import settings
from app.orchestrator.state import AgentState
from app.services import deepseek


LOGGER = logging.getLogger(__name__)

FALLBACK_CHAT_MESSAGE = "让我再确认一下要怎么帮你，可以再告诉我一次你想要做什么吗？"


ConversationToolName = Literal["request_generate_card", "defer_request", "push_chat_message"]
CoachPersona = Literal["gentle", "sparring", "balanced"]

DEFAULT_COACH_PERSONA: CoachPersona = "balanced"
CONVERSATION_TOOL_CHOICE = "required"
CONVERSATION_THINKING_DISABLED = {"type": "disabled"}

PERSONA_PROMPTS: dict[CoachPersona, str] = {
    "gentle": (
        "Coach persona: gentle. Lead with emotional safety and consent. Acknowledge pressure, "
        "lower the task density when needed, and offer a small next step without guilt. "
        "When hard data requires action, explain it softly and let the user choose between "
        "two manageable options."
    ),
    "sparring": (
        "Coach persona: sparring. Be direct, evidence-aware, and supportive without shaming. "
        "Name the risk when the user is avoiding important work, keep a clear stance, and "
        "offer a limited challenge the user can finish now."
    ),
    "balanced": (
        "Coach persona: balanced. Keep a calm coaching tone, acknowledge the user briefly, "
        "then make the next concrete move. Use recent response patterns from user_context: "
        "lean gentle when the user is low-energy or self-critical, and lean sparring when "
        "the user is stable but avoiding important work."
    ),
}

CONVERSATION_BUFFER_FEW_SHOTS = (
    "Conversation buffer few-shots:\n"
    "1. Self-doubt. User: \"我是不是太菜了，408 根本没戏。\" "
    "Good push_chat_message: \"先别急着给自己下结论。刚才这组题确实卡住了，但它只说明 B+ 树这一块需要拆小一点。我们先看一个最小例子，再决定要不要继续。\"\n"
    "2. User-model conflict. User: \"今天不想写题。\" "
    "Gentle style: \"可以，今天先降强度。要不要把原计划挪到明天，只保留 10 分钟复盘？\" "
    "Sparring style: \"我理解你想停一下，但你昨天数据结构也空了。我们不加量，只做 20 分钟轻量练习，做完就停。\" "
    "Balanced style: choose the softer or firmer variant from recent_response_pattern.\n"
    "3. Low mood. User: \"我今天状态很差，什么都不想干。\" "
    "Good push_chat_message: \"那今天先不追求完成量。我们把任务降到一个很小的动作：只整理一道错题，做完就算今天保住节奏。\"\n"
    "4. Immersive interruption. If the user is answering an immersive QuestionCard and another-card "
    "request appears, use defer_request instead of interrupting.\n"
    "5. Perfect session. If hard data says 10/10 correct, still request or keep a SessionSummaryCard; "
    "the chat can be brief and move to the next task."
)

CONVERSATION_TOOL_SCHEMA: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "request_generate_card",
            "description": "Ask LangGraph to generate or update a structured runtime card.",
            "parameters": {
                "type": "object",
                "required": ["target_card_type", "generator_input"],
                "properties": {
                    "target_card_type": {"type": "string"},
                    "target_card_state": {"type": "string"},
                    "generator_input": {"type": "object"},
                    "reason": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "defer_request",
            "description": "Defer a request until the current interaction can safely resume.",
            "parameters": {
                "type": "object",
                "required": ["reason"],
                "properties": {
                    "reason": {"type": "string"},
                    "event": {"type": "object"},
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "push_chat_message",
            "description": "Send one assistant chat message to the current thread.",
            "parameters": {
                "type": "object",
                "required": ["chat_message"],
                "properties": {
                    "chat_message": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
    },
]


class ConversationToolError(ValueError):
    pass


class RequestGenerateCardArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")

    target_card_type: str = Field(min_length=1, max_length=64)
    target_card_state: str | None = Field(default=None, max_length=32)
    generator_input: dict[str, Any] = Field(default_factory=dict)
    reason: str | None = Field(default=None, max_length=240)


class DeferRequestArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")

    reason: str = Field(min_length=1, max_length=240)
    event: dict[str, Any] = Field(default_factory=dict)


class PushChatMessageArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")

    chat_message: str = Field(min_length=1, max_length=1600)
    reason: str | None = Field(default=None, max_length=240)


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _normalize_persona(value: Any) -> CoachPersona:
    if value in {"gentle", "sparring", "balanced"}:
        return value
    return DEFAULT_COACH_PERSONA


def _persona_from_user_context(user_context: Any) -> CoachPersona | None:
    if not isinstance(user_context, dict):
        return None

    direct = user_context.get("coach_persona")
    if direct in {"gentle", "sparring", "balanced"}:
        return direct

    for key in ("user_profile", "profile"):
        nested = user_context.get(key)
        if isinstance(nested, dict) and nested.get("coach_persona") in {"gentle", "sparring", "balanced"}:
            return nested["coach_persona"]
    return None


def _load_coach_persona(state: AgentState) -> CoachPersona:
    from_context = _persona_from_user_context(state.get("user_context"))
    if from_context is not None:
        return from_context
    return _normalize_persona(state.get("coach_persona"))


def _conversation_thinking(model: str) -> dict[str, str] | None:
    if model in {"deepseek-v4-pro", "deepseek-reasoner"}:
        return CONVERSATION_THINKING_DISABLED
    return None


def _system_prompt(persona: CoachPersona) -> str:
    persona_prompt = PERSONA_PROMPTS.get(persona) or PERSONA_PROMPTS[DEFAULT_COACH_PERSONA]
    return (
        "You are ConversationAgent for a 408 exam learning agent.\n"
        f"{persona_prompt}\n"
        "Always call exactly one tool. Never answer with plain text.\n"
        "Use request_generate_card when the next user-visible result should be a card.\n"
        "Use defer_request when the request should wait for the current interaction to finish.\n"
        "Use push_chat_message for a concise assistant message.\n"
        f"{CONVERSATION_BUFFER_FEW_SHOTS}\n"
        "System-provided data is read-only. Do not invent study time, scores, submitted answers, "
        "card state, card id, or wrong-book history."
    )


def _history_messages(state: AgentState) -> list[dict[str, str]]:
    raw_history = state.get("conversation_history") or []
    if not isinstance(raw_history, list):
        return []

    messages: list[dict[str, str]] = []
    for item in raw_history[-8:]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "user")
        if role not in {"user", "assistant"}:
            role = "user"
        content = item.get("content")
        if content is None:
            content = item.get("text")
        if isinstance(content, list | dict):
            text = _json_dumps(content)
        else:
            text = str(content or "").strip()
        if text:
            messages.append({"role": role, "content": text})
    return messages


def _conversation_messages(state: AgentState, *, persona: CoachPersona) -> list[dict[str, str]]:
    event = state.get("event") or {}
    user_context = state.get("user_context") or {}
    current_card = state.get("current_card") or {}
    input_text = str(state.get("input_text") or "").strip()
    user_message = (
        "Current user input:\n"
        f"{input_text}\n\n"
        "Event JSON:\n"
        f"{_json_dumps(event)}\n\n"
        "Current card JSON:\n"
        f"{_json_dumps(current_card)}\n\n"
        "User context JSON:\n"
        f"{_json_dumps(user_context)}"
    )
    return [
        {"role": "system", "content": _system_prompt(persona)},
        *_history_messages(state),
        {"role": "user", "content": user_message},
    ]


def _route_update(route_kind: str, tool_name: ConversationToolName, args: dict[str, Any]) -> dict[str, Any]:
    return {
        "route_kind": route_kind,
        "conversation_tool": tool_name,
        "route": {
            "route_kind": route_kind,
            "conversation_tool": tool_name,
            **args,
        },
    }


def _request_generate_card_update(arguments: dict[str, Any]) -> dict[str, Any]:
    args = RequestGenerateCardArgs.model_validate(arguments)
    update = _route_update(
        "generate_card",
        "request_generate_card",
        args.model_dump(mode="json", exclude_none=True),
    )
    update["target_card_type"] = args.target_card_type
    if args.target_card_state:
        update["target_card_state"] = args.target_card_state
    update["generator_input"] = args.generator_input
    return update


def _defer_request_update(state: AgentState, arguments: dict[str, Any]) -> dict[str, Any]:
    args = DeferRequestArgs.model_validate(arguments)
    event = args.event or state.get("event") or {}
    update = {
        "route_kind": "defer",
        "conversation_tool": "defer_request",
        "deferred_reason": f"conversation:{args.reason}",
        "event": event,
    }
    if isinstance(event, dict) and event.get("input_text"):
        update["input_text"] = str(event["input_text"])
    return update


def _push_chat_message_update(arguments: dict[str, Any]) -> dict[str, Any]:
    args = PushChatMessageArgs.model_validate(arguments)
    update = _route_update(
        "push_chat_message",
        "push_chat_message",
        args.model_dump(mode="json", exclude_none=True),
    )
    update["chat_message"] = args.chat_message.strip()
    return update


def _tool_update(state: AgentState, *, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    try:
        if tool_name == "request_generate_card":
            return _request_generate_card_update(arguments)
        if tool_name == "defer_request":
            return _defer_request_update(state, arguments)
        if tool_name == "push_chat_message":
            return _push_chat_message_update(arguments)
    except ValidationError as exc:
        raise ConversationToolError(str(exc)) from exc
    raise ConversationToolError(f"unsupported conversation tool: {tool_name}")


async def converse_with_llm(state: AgentState) -> dict[str, Any]:
    persona = _load_coach_persona(state)
    model = settings.deepseek_conversation_model
    tool_call = await deepseek.chat_completion_tool(
        messages=_conversation_messages(state, persona=persona),
        timeout_seconds=int(settings.llm_plan_timeout_seconds),
        temperature=0.2,
        model=model,
        tools=CONVERSATION_TOOL_SCHEMA,
        tool_choice=CONVERSATION_TOOL_CHOICE,
        thinking=_conversation_thinking(model),
    )
    update = _tool_update(state, tool_name=tool_call.name, arguments=tool_call.arguments)
    update["coach_persona"] = persona
    return update


def _run_converse_with_llm(state: AgentState) -> dict[str, Any]:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(converse_with_llm(state))
    raise deepseek.DeepSeekError(
        "event_loop_running",
        "ConversationAgent sync node cannot run inside an active event loop",
    )


def _fallback_push_chat_message(
    state: AgentState,
    *,
    reason: str,
    chat_message: str = FALLBACK_CHAT_MESSAGE,
) -> dict[str, Any]:
    persona = _load_coach_persona(state)
    update = _route_update(
        "push_chat_message",
        "push_chat_message",
        {"chat_message": chat_message, "reason": reason, "fallback": True},
    )
    update["chat_message"] = chat_message
    update["coach_persona"] = persona
    return update


def conversation_node(state: AgentState) -> dict[str, Any]:
    if not str(state.get("input_text") or "").strip() and not state.get("event"):
        return {"route_kind": "noop", "conversation_tool": "noop"}
    try:
        return _run_converse_with_llm(state)
    except ConversationToolError as exc:
        LOGGER.warning("conversation_tool_fallback user_id=%s error=%s", state.get("user_id"), exc)
        return _fallback_push_chat_message(state, reason=f"tool_error:{exc}")
    except ValidationError as exc:
        LOGGER.warning("conversation_validation_fallback user_id=%s error=%s", state.get("user_id"), exc)
        return _fallback_push_chat_message(state, reason="tool_validation_error")
    except deepseek.DeepSeekError as exc:
        LOGGER.warning("conversation_llm_fallback user_id=%s error=%s", state.get("user_id"), exc)
        return _fallback_push_chat_message(state, reason=f"llm_error:{exc.code}")
