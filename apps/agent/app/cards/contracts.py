from __future__ import annotations

from datetime import datetime
from typing import Literal, get_args
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


CoachPersona = Literal["gentle", "sparring", "balanced"]

CardType = Literal[
    # Active card types (12)
    "plan_card",
    "question_card",
    "session_summary",
    "concept_explanation_card",
    "wrong_book_card",
    "daily_retrospective",
    "self_assessment",
    "diagnostic_test",
    "practice_question",
    "review_question",
    "practice_summary",
    "review_summary",
    # Legacy / deprecated card types kept for 90 days of historical rendering.
    "home_ask_agent_card",
    "onboarding_welcome",
    "greeting",
]

DEPRECATED_CARD_TYPES: frozenset[str] = frozenset(
    {"home_ask_agent_card", "onboarding_welcome", "greeting"}
)

CardState = Literal["pending", "active", "in_progress", "submitted", "completed", "dismissed", "error", "failed", "archived"]
CardActionKind = Literal["primary", "secondary", "danger", "ghost"]
CardActionHandler = Literal["server", "client"]

PLAN_CARD_ACTIONS = frozenset({"adopt", "regenerate", "start_task", "request_adjust"})
QUESTION_CARD_ACTIONS = frozenset({"submit", "save_draft", "dismiss", "ask_agent"})
SESSION_SUMMARY_ACTIONS = frozenset({"toggle_wrong_book", "expand_analysis", "dismiss", "back_to_home"})
CONCEPT_EXPLANATION_ACTIONS = frozenset(
    {"annotate", "append", "mark_understood", "request_redo", "dismiss", "mark_helpful", "practice_with_concept"}
)
WRONG_BOOK_ACTIONS = frozenset({"start_review", "remove_permanently", "dismiss"})
DAILY_RETROSPECTIVE_ACTIONS = frozenset(
    {"acknowledge", "request_detail", "dismiss", "add_reflection", "skip_next_plan", "generate_next_day_plan"}
)
SELF_ASSESSMENT_ACTIONS = frozenset({"submit", "retake", "dismiss"})
DIAGNOSTIC_TEST_ACTIONS = frozenset({"submit", "dismiss"})
LEGACY_HOME_ACTIONS = frozenset({"ask_agent", "dismiss"})
LEGACY_PASSIVE_ACTIONS = frozenset({"dismiss"})

CARD_ACTION_WHITELIST: dict[str, frozenset[str]] = {
    "plan_card": PLAN_CARD_ACTIONS,
    "question_card": QUESTION_CARD_ACTIONS,
    "session_summary": SESSION_SUMMARY_ACTIONS,
    "concept_explanation_card": CONCEPT_EXPLANATION_ACTIONS,
    "wrong_book_card": WRONG_BOOK_ACTIONS,
    "daily_retrospective": DAILY_RETROSPECTIVE_ACTIONS,
    "self_assessment": SELF_ASSESSMENT_ACTIONS,
    "diagnostic_test": DIAGNOSTIC_TEST_ACTIONS,
    "practice_question": QUESTION_CARD_ACTIONS,
    "review_question": QUESTION_CARD_ACTIONS,
    "practice_summary": SESSION_SUMMARY_ACTIONS,
    "review_summary": SESSION_SUMMARY_ACTIONS,
    "home_ask_agent_card": LEGACY_HOME_ACTIONS,
    "onboarding_welcome": LEGACY_PASSIVE_ACTIONS,
    "greeting": LEGACY_PASSIVE_ACTIONS,
}


_CARD_TYPE_VALUES = frozenset(get_args(CardType))
_missing_from_whitelist = _CARD_TYPE_VALUES - CARD_ACTION_WHITELIST.keys()
_extra_in_whitelist = CARD_ACTION_WHITELIST.keys() - _CARD_TYPE_VALUES
if _missing_from_whitelist or _extra_in_whitelist:
    raise RuntimeError(
        "CARD_ACTION_WHITELIST is out of sync with CardType Literal; "
        f"missing={sorted(_missing_from_whitelist)} extra={sorted(_extra_in_whitelist)}"
    )


class CardOriginRef(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ref_type: str = Field(min_length=1, max_length=64)
    ref_id: str = Field(min_length=1, max_length=128)
    label: str | None = Field(default=None, max_length=200)
    id: str | None = Field(default=None, max_length=128)
    navigable: bool = False


class CardOrigin(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["single", "multi", "analytical"] | None = None
    refs: list[CardOriginRef] = Field(default_factory=list)
    label: str | None = Field(default=None, max_length=240)


class CardAction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action_id: str = Field(min_length=1, max_length=64)
    label: str | None = Field(default=None, max_length=80)
    kind: CardActionKind = "secondary"
    handler: CardActionHandler = "server"
    disabled: bool = False
    disabled_reason: str | None = Field(default=None, max_length=200)


class RuntimeCardPart(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["card"] = "card"
    card_id: UUID
    card_type: CardType
    card_version: str = Field(pattern=r"^\d+\.\d+$")
    state: CardState
    payload: dict
    actions: list[CardAction] = Field(default_factory=list)
    meta: dict | None = None
    origin: CardOrigin | None = None

    @model_validator(mode="after")
    def action_ids_must_be_whitelisted(self) -> "RuntimeCardPart":
        allowed = CARD_ACTION_WHITELIST.get(self.card_type)
        if allowed is None:
            raise ValueError(f"no action whitelist registered for card_type={self.card_type}")
        unknown = sorted({action.action_id for action in self.actions} - allowed)
        if unknown:
            raise ValueError(f"{self.card_type} action_id not allowed: {','.join(unknown)}")
        return self


class UserProfilePayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    user_id: int
    coach_persona: CoachPersona | None = None
    self_assessment_history: list[dict] = Field(default_factory=list)
    onboarding_status: Literal["not_started", "in_progress", "completed", "skipped"] = "not_started"
    onboarding_completed_at: datetime | None = None


class MessageRuntimeFields(BaseModel):
    model_config = ConfigDict(extra="ignore")

    origin: CardOrigin | None = None
    coach_persona: CoachPersona | None = None
    previous_version_id: UUID | None = None


class SessionStatePayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    user_id: int
    thread_id: UUID | None = None
    card_id: UUID | None = None
    state_key: str = Field(min_length=1, max_length=64)
    state_payload: dict = Field(default_factory=dict)
    expires_at: datetime | None = None
    cleared_at: datetime | None = None


class DeferredEventFields(BaseModel):
    model_config = ConfigDict(extra="ignore")

    payload_schema_version: int | None = Field(default=None, ge=1)
    deferred_at: datetime | None = None
    deferred_reason: str | None = Field(default=None, max_length=128)
