from __future__ import annotations

from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.cards.contracts import CardOrigin
from app.cards.session_summary import SESSION_SUMMARY_CARD_TYPE, SESSION_SUMMARY_CARD_VERSION
from app.orchestrator.nodes.guard import validate_card_part
from app.orchestrator.origin_assembler import OriginAssembler


class PracticeSummaryInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    session_id: str = Field(min_length=1)
    plan_task_id: str | None = None
    plan_task_title: str | None = None
    correct: int = Field(ge=0)
    total: int = Field(ge=0)
    time_spent_ms: int = Field(ge=0)
    wrong_question_uids: list[str] = Field(default_factory=list)
    wrong_book_added: int = Field(ge=0)
    next_suggestion: str | None = None
    review_task_candidate: dict | None = None
    origin: CardOrigin | None = None


class ReviewSummaryInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    session_id: str = Field(min_length=1)
    plan_task_id: str | None = None
    plan_task_title: str | None = None
    correct: int = Field(ge=0)
    total: int = Field(ge=0)
    time_spent_ms: int = Field(ge=0)
    mastered_added: int = Field(ge=0)
    wrong_question_uids: list[str] = Field(default_factory=list)
    new_next_review_summary: str
    origin: CardOrigin | None = None


class SessionSummaryPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    mode: Literal["practice_summary", "review_summary", "diagnostic_summary", "mock_exam_summary"]
    session_id: str = Field(min_length=1)
    plan_task_id: str | None = None
    plan_task_title: str | None = None
    correct: int = Field(ge=0)
    total: int = Field(ge=0)
    accuracy: float = Field(ge=0, le=1)
    time_spent_ms: int = Field(ge=0)
    wrong_question_uids: list[str] = Field(default_factory=list)
    wrong_book_added: int | None = Field(default=None, ge=0)
    mastered_added: int | None = Field(default=None, ge=0)
    new_next_review_summary: str | None = None
    next_suggestion: str | None = None
    review_task_candidate: dict | None = None

    @model_validator(mode="after")
    def counts_must_be_consistent(self) -> "SessionSummaryPayload":
        if self.correct > self.total:
            raise ValueError("correct cannot exceed total")
        expected = float(self.correct / self.total) if self.total else 0.0
        if abs(float(self.accuracy) - expected) > 0.000001:
            raise ValueError("accuracy must equal correct / total")
        return self


class SessionSummaryAction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action_id: Literal["back_to_home", "adopt_review_suggestion"]
    label: str
    kind: Literal["primary", "secondary"] = "primary"
    handler: Literal["client", "server"] = "client"


class SessionSummaryCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["card"] = "card"
    card_id: str = Field(default_factory=lambda: str(uuid4()))
    card_type: Literal["session_summary"] = SESSION_SUMMARY_CARD_TYPE
    card_version: Literal["1.0"] = SESSION_SUMMARY_CARD_VERSION
    state: Literal["active"] = "active"
    payload: SessionSummaryPayload
    actions: list[SessionSummaryAction]
    meta: dict
    origin: CardOrigin


class SummaryGenerator:
    def generate_practice_card(self, data: PracticeSummaryInput) -> dict:
        payload = SessionSummaryPayload(
            mode="practice_summary",
            session_id=data.session_id,
            plan_task_id=data.plan_task_id,
            plan_task_title=data.plan_task_title,
            correct=data.correct,
            total=data.total,
            accuracy=self._accuracy(data.correct, data.total),
            time_spent_ms=data.time_spent_ms,
            wrong_question_uids=data.wrong_question_uids,
            wrong_book_added=data.wrong_book_added,
            next_suggestion=data.next_suggestion or "返回首页查看下一项计划任务。",
            review_task_candidate=data.review_task_candidate,
        )
        actions = [SessionSummaryAction(action_id="back_to_home", label="返回首页")]
        if data.review_task_candidate:
            actions.insert(
                0,
                SessionSummaryAction(
                    action_id="adopt_review_suggestion",
                    label="加入明日复习",
                    kind="primary",
                    handler="server",
                ),
            )
        card = SessionSummaryCard(
            payload=payload,
            actions=actions,
            meta={"source": "system", "journey": "journey_5_practice"},
            origin=data.origin or OriginAssembler.for_session_summary(
                session_id=data.session_id,
                plan_task_id=data.plan_task_id,
                mode="practice_summary",
            ),
        )
        return self._validated(card)

    def generate_review_card(self, data: ReviewSummaryInput) -> dict:
        payload = SessionSummaryPayload(
            mode="review_summary",
            session_id=data.session_id,
            plan_task_id=data.plan_task_id,
            plan_task_title=data.plan_task_title,
            correct=data.correct,
            total=data.total,
            accuracy=self._accuracy(data.correct, data.total),
            time_spent_ms=data.time_spent_ms,
            wrong_question_uids=data.wrong_question_uids,
            mastered_added=data.mastered_added,
            new_next_review_summary=data.new_next_review_summary,
        )
        card = SessionSummaryCard(
            payload=payload,
            actions=[SessionSummaryAction(action_id="back_to_home", label="返回首页")],
            meta={"source": "system", "journey": "journey_6_wrong_review"},
            origin=data.origin or OriginAssembler.for_session_summary(
                session_id=data.session_id,
                plan_task_id=data.plan_task_id,
                mode="review_summary",
            ),
        )
        return self._validated(card)

    @staticmethod
    def _accuracy(correct: int, total: int) -> float:
        return float(correct / total) if total else 0.0

    @staticmethod
    def _validated(card: SessionSummaryCard) -> dict:
        data = card.model_dump(mode="json", exclude_none=True)
        validate_card_part(data)
        return data
