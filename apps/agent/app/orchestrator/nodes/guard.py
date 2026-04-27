from __future__ import annotations

import logging
from typing import Any

from jsonschema import Draft202012Validator, ValidationError as JsonSchemaValidationError
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.cards.contracts import CARD_ACTION_WHITELIST, RuntimeCardPart


LOGGER = logging.getLogger(__name__)

CARD_SOURCE_LLM = "llm"


class GuardRejected(ValueError):
    def __init__(self, code: str, message: str, *, field: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.field = field


class _PayloadModel(BaseModel):
    model_config = ConfigDict(extra="allow")

    system_fields: list[str] = Field(default_factory=list)


class PlanCardPayload(_PayloadModel):
    mode: str = "weekly"
    scope: str
    rationale: str
    tasks: list[dict] | None = None
    phases: list[dict] | None = None

    @model_validator(mode="after")
    def payload_shape_must_match_mode(self) -> "PlanCardPayload":
        if self.mode == "long_term":
            if self.phases is None:
                raise ValueError("long_term plan_card requires phases")
            if self.tasks:
                raise ValueError("long_term plan_card must not include tasks")
        elif self.tasks is None:
            raise ValueError("weekly plan_card requires tasks")
        return self


class QuestionCardPayload(_PayloadModel):
    context: str
    mode: str
    question_uid: str
    sequence_number: int
    total_questions: int
    options: list[dict]


class SessionSummaryPayload(_PayloadModel):
    mode: str
    session_id: str
    correct: int
    total: int
    accuracy: float

    @model_validator(mode="after")
    def accuracy_must_be_ratio(self) -> "SessionSummaryPayload":
        if self.total < 0 or self.correct < 0 or self.correct > self.total:
            raise ValueError("correct/total invalid")
        if not 0 <= self.accuracy <= 1:
            raise ValueError("accuracy must be between 0 and 1")
        return self


class ConceptExplanationCardPayload(_PayloadModel):
    concept_explanation_id: str
    point_id: str
    point_name: str
    subject: str
    explanation_md: str


class WrongBookCardPayload(_PayloadModel):
    due_today_count: int
    total_open_count: int

    @model_validator(mode="after")
    def counts_must_be_non_negative(self) -> "WrongBookCardPayload":
        if self.due_today_count < 0 or self.total_open_count < 0:
            raise ValueError("counts must be non-negative")
        return self


class PlanAdjustmentCardPayload(_PayloadModel):
    pending_count: int
    candidates: list[dict]
    updated_at: str

    @model_validator(mode="after")
    def pending_count_must_match_candidates(self) -> "PlanAdjustmentCardPayload":
        if self.pending_count < 0:
            raise ValueError("pending_count must be non-negative")
        if self.pending_count != len(self.candidates):
            raise ValueError("pending_count must equal candidates length")
        return self


class DailyRetrospectivePayload(_PayloadModel):
    retrospective_id: str
    local_date: str
    status: str
    segments: dict


class SelfAssessmentPayload(_PayloadModel):
    subjects: list[str]
    entries: dict


class DiagnosticTestPayload(_PayloadModel):
    phase: str
    diagnostic_test_id: str
    questions: list[dict]
    answers: dict


SYSTEM_FIELD_DENY_LIST: dict[str, frozenset[str]] = {
    "question_card": frozenset(
        {
            "question_uid",
            "sequence_number",
            "total_questions",
            "options",
            "answer",
            "correct_answer",
        }
    ),
    "practice_question": frozenset(
        {
            "question_uid",
            "sequence_number",
            "total_questions",
            "options",
            "answer",
            "correct_answer",
        }
    ),
    "review_question": frozenset(
        {
            "question_uid",
            "sequence_number",
            "total_questions",
            "options",
            "answer",
            "correct_answer",
        }
    ),
    "diagnostic_test": frozenset(
        {
            "diagnostic_test_id",
            "phase",
            "questions",
            "answers",
        }
    ),
    "session_summary": frozenset(
        {
            "session_id",
            "correct",
            "total",
            "accuracy",
            "time_spent_ms",
            "total_time_ms",
        }
    ),
    "practice_summary": frozenset(
        {
            "session_id",
            "correct",
            "total",
            "accuracy",
            "time_spent_ms",
            "total_time_ms",
        }
    ),
    "review_summary": frozenset(
        {
            "session_id",
            "correct",
            "total",
            "accuracy",
            "time_spent_ms",
            "total_time_ms",
        }
    ),
    "concept_explanation_card": frozenset(
        {
            "concept_explanation_id",
            "point_id",
            "point_name",
            "subject",
            "chapter",
            "alignment",
        }
    ),
    "wrong_book_card": frozenset(
        {
            "due_today_count",
            "total_open_count",
            "recent_added_count",
        }
    ),
    "plan_adjustment_card": frozenset(
        {
            "pending_count",
            "candidates",
            "updated_at",
        }
    ),
    "daily_retrospective": frozenset(
        {
            "retrospective_id",
            "local_date",
            "status",
            "segments.header",
            "segments.evidence",
            "segments.mastery",
        }
    ),
    "self_assessment": frozenset(
        {
            "subjects",
        }
    ),
}


PAYLOAD_MODELS: dict[str, type[_PayloadModel]] = {
    "plan_card": PlanCardPayload,
    "question_card": QuestionCardPayload,
    "practice_question": QuestionCardPayload,
    "review_question": QuestionCardPayload,
    "session_summary": SessionSummaryPayload,
    "practice_summary": SessionSummaryPayload,
    "review_summary": SessionSummaryPayload,
    "concept_explanation_card": ConceptExplanationCardPayload,
    "wrong_book_card": WrongBookCardPayload,
    "plan_adjustment_card": PlanAdjustmentCardPayload,
    "daily_retrospective": DailyRetrospectivePayload,
    "self_assessment": SelfAssessmentPayload,
    "diagnostic_test": DiagnosticTestPayload,
}


def _object_schema(required: list[str], properties: dict[str, dict]) -> dict:
    return {
        "type": "object",
        "required": required,
        "properties": {
            **properties,
            "system_fields": {"type": "array", "items": {"type": "string"}},
        },
        "additionalProperties": True,
    }


PAYLOAD_JSON_SCHEMAS: dict[str, dict] = {
    "plan_card": _object_schema(
        ["scope", "rationale"],
        {
            "mode": {"type": "string", "enum": ["long_term", "weekly", "mid_term", "today"]},
            "scope": {"type": "string", "minLength": 1},
            "rationale": {"type": "string"},
            "tasks": {"type": "array"},
            "phases": {"type": "array"},
        },
    ),
    "question_card": _object_schema(
        ["context", "mode", "question_uid", "sequence_number", "total_questions", "options"],
        {
            "context": {"type": "string", "minLength": 1},
            "mode": {"type": "string", "minLength": 1},
            "question_uid": {"type": "string", "minLength": 1},
            "sequence_number": {"type": "integer", "minimum": 1},
            "total_questions": {"type": "integer", "minimum": 1},
            "options": {"type": "array"},
        },
    ),
    "session_summary": _object_schema(
        ["mode", "session_id", "correct", "total", "accuracy"],
        {
            "mode": {"type": "string", "minLength": 1},
            "session_id": {"type": "string", "minLength": 1},
            "correct": {"type": "integer", "minimum": 0},
            "total": {"type": "integer", "minimum": 0},
            "accuracy": {"type": "number", "minimum": 0, "maximum": 1},
        },
    ),
    "concept_explanation_card": _object_schema(
        ["concept_explanation_id", "point_id", "point_name", "subject", "explanation_md"],
        {
            "concept_explanation_id": {"type": "string", "minLength": 1},
            "point_id": {"type": "string", "minLength": 1},
            "point_name": {"type": "string", "minLength": 1},
            "subject": {"type": "string", "enum": ["DS", "CO", "OS", "CN"]},
            "explanation_md": {"type": "string", "minLength": 1},
        },
    ),
    "wrong_book_card": _object_schema(
        ["due_today_count", "total_open_count"],
        {
            "due_today_count": {"type": "integer", "minimum": 0},
            "total_open_count": {"type": "integer", "minimum": 0},
        },
    ),
    "plan_adjustment_card": _object_schema(
        ["pending_count", "candidates", "updated_at"],
        {
            "pending_count": {"type": "integer", "minimum": 0},
            "candidates": {"type": "array"},
            "updated_at": {"type": "string", "minLength": 1},
        },
    ),
    "daily_retrospective": _object_schema(
        ["retrospective_id", "local_date", "status", "segments"],
        {
            "retrospective_id": {"type": "string", "minLength": 1},
            "local_date": {"type": "string", "minLength": 1},
            "status": {"type": "string", "minLength": 1},
            "segments": {"type": "object"},
        },
    ),
    "self_assessment": _object_schema(
        ["subjects", "entries"],
        {
            "subjects": {"type": "array", "items": {"type": "string"}},
            "entries": {"type": "object"},
        },
    ),
    "diagnostic_test": _object_schema(
        ["phase", "diagnostic_test_id", "questions", "answers"],
        {
            "phase": {"type": "string", "minLength": 1},
            "diagnostic_test_id": {"type": "string", "minLength": 1},
            "questions": {"type": "array", "minItems": 1},
            "answers": {"type": "object"},
        },
    ),
}
PAYLOAD_JSON_SCHEMAS["practice_question"] = PAYLOAD_JSON_SCHEMAS["question_card"]
PAYLOAD_JSON_SCHEMAS["review_question"] = PAYLOAD_JSON_SCHEMAS["question_card"]
PAYLOAD_JSON_SCHEMAS["practice_summary"] = PAYLOAD_JSON_SCHEMAS["session_summary"]
PAYLOAD_JSON_SCHEMAS["review_summary"] = PAYLOAD_JSON_SCHEMAS["session_summary"]


ALLOWED_STATE_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"pending", "active", "in_progress", "completed", "dismissed", "error", "failed"},
    "active": {"active", "pending", "submitted", "completed", "dismissed", "error", "failed"},
    "in_progress": {"in_progress", "submitted", "completed", "dismissed", "error", "failed"},
    "submitted": {"submitted", "completed", "dismissed", "error", "failed"},
    "completed": {"completed"},
    "dismissed": {"dismissed"},
    "error": {"error", "pending"},
    "failed": {"failed", "pending"},
    "archived": {"archived"},
}


def _reject(code: str, message: str, *, field: str | None = None) -> None:
    LOGGER.warning("guard_rejected code=%s field=%s message=%s", code, field, message)
    raise GuardRejected(code, message, field=field)


def _card_source(card: dict, source: str | None = None) -> str:
    meta = card.get("meta") if isinstance(card.get("meta"), dict) else {}
    declared = meta.get("source")
    if declared:
        return str(declared)
    if source:
        return source
    return "system"


def _path_exists(payload: dict, path: str) -> bool:
    current: Any = payload
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return False
        current = current[part]
    return True


def _merge_card_patch(card: dict, patch: dict) -> dict:
    next_card = {**card}
    for key, value in patch.items():
        if key == "payload" and isinstance(value, dict):
            current_payload = next_card.get("payload")
            if not isinstance(current_payload, dict):
                current_payload = {}
            next_card["payload"] = {**current_payload, **value}
            continue
        next_card[key] = value
    return next_card


def validate_system_fields(payload: dict, *, source: str, card_type: str | None = None) -> None:
    if source != CARD_SOURCE_LLM:
        return

    deny_list = SYSTEM_FIELD_DENY_LIST.get(card_type or "", frozenset())
    enforced_hits = sorted(field for field in deny_list if _path_exists(payload, field))
    if enforced_hits:
        _reject(
            "system_field_overwrite",
            f"LLM 输出不得写入硬数据字段: {','.join(enforced_hits)}",
            field="payload",
        )

    system_fields = payload.get("system_fields")
    if system_fields is None:
        return
    if not isinstance(system_fields, list) or not all(isinstance(item, str) for item in system_fields):
        _reject("system_fields_invalid", "payload.system_fields 必须是字符串数组", field="payload.system_fields")
    declared_hits = [field for field in system_fields if field != "system_fields" and _path_exists(payload, field)]
    if declared_hits:
        _reject(
            "system_field_overwrite",
            f"LLM 输出不得写入硬数据字段: {','.join(sorted(declared_hits))}",
            field="payload.system_fields",
        )


def validate_card_payload(card_type: str, payload: dict, *, source: str = "system") -> dict:
    if not isinstance(payload, dict):
        _reject("payload_invalid", "payload 必须是 object", field="payload")
    model = PAYLOAD_MODELS.get(card_type)
    schema = PAYLOAD_JSON_SCHEMAS.get(card_type)
    if model is None or schema is None:
        _reject("unknown_card_type", f"未知 card_type: {card_type}", field="card_type")

    try:
        parsed = model.model_validate(payload)
    except ValidationError as exc:
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(part) for part in first.get("loc", ("payload",)))
        _reject("pydantic_payload_invalid", str(first.get("msg") or exc), field=f"payload.{loc}")

    try:
        Draft202012Validator(schema).validate(payload)
    except JsonSchemaValidationError as exc:
        field_path = ".".join(str(part) for part in exc.absolute_path)
        _reject("jsonschema_payload_invalid", exc.message, field=f"payload.{field_path}" if field_path else "payload")

    validate_system_fields(payload, source=source, card_type=card_type)
    return parsed.model_dump(mode="json")


def validate_action(card_type: str, action_id: str) -> None:
    allowed = CARD_ACTION_WHITELIST.get(card_type)
    if allowed is None:
        _reject("unknown_card_type", f"未知 card_type: {card_type}", field="card_type")
    if action_id not in allowed:
        _reject("action_not_allowed", f"{card_type} 不允许 action_id={action_id}", field="actions.action_id")


def validate_state_transition(from_state: str | None, to_state: str) -> None:
    if from_state is None:
        if to_state not in ALLOWED_STATE_TRANSITIONS:
            _reject("state_invalid", f"未知 state: {to_state}", field="state")
        return
    allowed = ALLOWED_STATE_TRANSITIONS.get(from_state)
    if allowed is None:
        _reject("state_invalid", f"未知 from_state: {from_state}", field="state")
    if to_state not in allowed:
        _reject("state_transition_invalid", f"非法状态转换: {from_state} -> {to_state}", field="state")


def validate_card_part(card: dict, *, previous_state: str | None = None, source: str | None = None) -> dict:
    try:
        RuntimeCardPart.model_validate(card)
    except ValidationError as exc:
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(part) for part in first.get("loc", ("card",)))
        _reject("card_part_invalid", str(first.get("msg") or exc), field=loc)

    card_type = str(card.get("card_type") or "")
    state = str(card.get("state") or "")
    validate_state_transition(previous_state, state)
    for action in card.get("actions") or []:
        if isinstance(action, dict):
            validate_action(card_type, str(action.get("action_id") or ""))
    validate_card_payload(card_type, card.get("payload") or {}, source=_card_source(card, source))
    return card


def validate_message_content(content: list[dict], *, source: str | None = None) -> list[dict]:
    for part in content:
        if isinstance(part, dict) and part.get("type") == "card":
            validate_card_part(part, source=source)
    return content


def validate_card_patch(card: dict, patch: dict, *, source: str | None = None) -> dict:
    if not isinstance(patch, dict):
        _reject("patch_invalid", "patch 必须是 object", field="patch")
    previous_state = str(card.get("state") or "")
    patched_card = _merge_card_patch(card, patch)
    validate_card_part(patched_card, previous_state=previous_state, source=source)
    return patched_card


def guard_node(state: dict) -> dict:
    card = state.get("card")
    if isinstance(card, dict):
        validate_card_part(card, source=str(state.get("source") or "llm"))
    cards = state.get("cards")
    if isinstance(cards, list):
        for item in cards:
            if isinstance(item, dict):
                validate_card_part(item, source=str(state.get("source") or "llm"))
    card_patch = state.get("card_patch")
    current_card = state.get("current_card")
    if isinstance(card_patch, dict) and isinstance(current_card, dict):
        validate_card_patch(current_card, card_patch, source=str(state.get("source") or "llm"))
    return state
