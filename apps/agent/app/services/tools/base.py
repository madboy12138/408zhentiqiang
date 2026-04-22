from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from pydantic import BaseModel
from sqlalchemy.orm import Session


ToolExecutor = Callable[[Session], dict]


class ToolError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ToolSpec:
    """Tool metadata exposed to the LLM.

    is_side_effect means executor-level protection is required because the tool may
    mutate DB state, call an external service, or emit durable timeline events.
    """

    name: str
    description: str
    schema: type[BaseModel]
    execute: Callable[[Session], dict]
    is_side_effect: bool = False
    timeout_seconds: float | None = None

    def to_deepseek_tool(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.schema.model_json_schema(),
            },
        }


@dataclass
class ToolContextState:
    last_intent_type: str | None = None
    last_intent_confidence: float | None = None
    last_intent_point_ids: list[str] = field(default_factory=list)
    last_out_of_scope: bool = False
    last_concept_card_id: str | None = None
    last_concept_alignment: str | None = None


@dataclass
class ToolContext:
    thread_id: object
    assistant_message_id: object
    user_message_id: object | None
    user_id: int
    round_num: int
    raw_user_text: str
    state: ToolContextState
    _side_effects: list[str] = field(default_factory=list)

    @property
    def last_intent_type(self) -> str | None:
        return self.state.last_intent_type

    @property
    def last_intent_confidence(self) -> float | None:
        return self.state.last_intent_confidence

    @property
    def last_intent_point_ids(self) -> list[str]:
        return list(self.state.last_intent_point_ids)

    @property
    def last_out_of_scope(self) -> bool:
        return bool(self.state.last_out_of_scope)

    def note_side_effect(self, label: str) -> None:
        if label:
            self._side_effects.append(str(label))

    @property
    def last_concept_card_id(self) -> str | None:
        return self.state.last_concept_card_id

    @property
    def last_concept_alignment(self) -> str | None:
        return self.state.last_concept_alignment

    def remember_concept_card(self, *, card_id: str, alignment: str) -> None:
        self.state.last_concept_card_id = str(card_id)
        self.state.last_concept_alignment = str(alignment)

    def consume_side_effects(self) -> list[str]:
        return list(self._side_effects)
