from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.cards.contracts import CardOrigin
from app.cards.diagnostic_test import DIAGNOSTIC_TEST_CARD_TYPE, DIAGNOSTIC_TEST_CARD_VERSION
from app.cards.question_card import QUESTION_CARD_TYPE, QUESTION_CARD_VERSION
from app.orchestrator.nodes.guard import validate_card_part, validate_card_patch
from app.orchestrator.origin_assembler import OriginAssembler


QuestionContext = Literal["practice", "review", "diagnostic", "diagnostic_inline", "mock_exam"]
QuestionMode = Literal["practice", "review", "diagnostic", "mock_exam", "timed", "mock"]


class QuestionInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    context: QuestionContext
    mode: QuestionMode
    session_id: str | None = None
    plan_task_id: str | None = None
    wrong_book_item_id: int | None = None
    sequence_number: int = Field(ge=1)
    total_questions: int = Field(ge=1)
    question_uid: str = Field(min_length=1)
    exam_code: str = Field(min_length=1)
    section: str
    title: str | None = None
    stem: str
    options: list[dict] = Field(default_factory=list)
    point_ids: list[str] = Field(default_factory=list)
    previous_attempt: dict | None = None
    journey: str = "journey_5_practice"
    include_review_placeholders: bool = False
    origin: CardOrigin | None = None

    @classmethod
    def from_practice(cls, *, session: Any, question: Any, sequence_number: int) -> "QuestionInput":
        return cls(
            context="practice",
            mode="practice",
            session_id=str(getattr(session, "id")),
            plan_task_id=str(getattr(session, "plan_task_id")) if getattr(session, "plan_task_id", None) else None,
            sequence_number=sequence_number,
            total_questions=int(getattr(session, "total_questions")),
            question_uid=getattr(question, "question_uid"),
            exam_code=getattr(question, "exam_code"),
            section=str(getattr(question, "section", "") or "").upper(),
            title=getattr(question, "title", None),
            stem=getattr(question, "stem"),
            options=getattr(question, "options", None) or [],
            point_ids=getattr(question, "point_ids", None) or [],
            journey="journey_5_practice",
        )

    @classmethod
    def from_review(
        cls,
        *,
        session: Any,
        wrong_book_item: Any,
        question: Any,
        sequence_number: int,
        previous_attempt: dict | None,
    ) -> "QuestionInput":
        return cls(
            context="review",
            mode="practice",
            session_id=str(getattr(session, "id")),
            plan_task_id=str(getattr(session, "plan_task_id")) if getattr(session, "plan_task_id", None) else None,
            wrong_book_item_id=int(getattr(wrong_book_item, "id")),
            sequence_number=sequence_number,
            total_questions=int(getattr(session, "total_questions")),
            question_uid=getattr(question, "question_uid"),
            exam_code=getattr(question, "exam_code"),
            section=str(getattr(question, "section", "") or "").upper(),
            title=getattr(question, "title", None),
            stem=getattr(question, "stem"),
            options=getattr(question, "options", None) or [],
            point_ids=getattr(question, "point_ids", None) or [],
            previous_attempt=previous_attempt,
            journey="journey_6_wrong_review",
            include_review_placeholders=True,
        )

    @model_validator(mode="after")
    def review_requires_wrong_book_item(self) -> "QuestionInput":
        if self.context == "review" and self.wrong_book_item_id is None:
            raise ValueError("review question requires wrong_book_item_id")
        return self


class QuestionPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    context: QuestionContext
    mode: QuestionMode
    session_id: str | None = None
    plan_task_id: str | None = None
    wrong_book_item_id: int | None = None
    sequence_number: int
    total_questions: int
    question_uid: str
    exam_code: str
    section: str
    title: str | None = None
    stem: str
    options: list[dict]
    point_ids: list[str] = Field(default_factory=list)
    previous_attempt: dict | None = None
    submitted: bool | None = None
    selected: str | None = None
    correct: bool | None = None
    answer: str | None = None
    correct_answer: str | None = None
    analysis: str | None = None
    time_spent_ms: int | None = None
    mastered: bool | None = None
    submitted_at: str | None = None


class QuestionAction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action_id: Literal["submit", "ask_agent"]
    label: str
    kind: Literal["primary", "secondary"] = "primary"
    handler: Literal["server"] = "server"


class QuestionCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["card"] = "card"
    card_id: str = Field(default_factory=lambda: str(uuid4()))
    card_type: Literal["question_card"] = QUESTION_CARD_TYPE
    card_version: Literal["1.0"] = QUESTION_CARD_VERSION
    state: Literal["active", "submitted"] = "active"
    payload: QuestionPayload
    actions: list[QuestionAction]
    meta: dict
    origin: CardOrigin


class QuestionSubmitPatchInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    selected: str = Field(min_length=1, max_length=4)
    correct: bool
    correct_answer: str = Field(min_length=1, max_length=16)
    analysis: str | None = None
    time_spent_ms: int = Field(default=0, ge=0)
    submitted_at: datetime | str
    mastered: bool | None = None


class DiagnosticQuestionInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sequence_number: int = Field(ge=1)
    question_uid: str = Field(min_length=1)
    section: str
    difficulty: str
    title: str | None = None
    stem: str
    options: list[dict] = Field(default_factory=list)
    point_ids: list[str] = Field(default_factory=list)

    @classmethod
    def from_question(cls, *, sequence_number: int, question: Any, difficulty: str) -> "DiagnosticQuestionInput":
        return cls(
            sequence_number=sequence_number,
            question_uid=getattr(question, "question_uid"),
            section=str(getattr(question, "section", "") or "").upper(),
            difficulty=difficulty,
            title=getattr(question, "title", None),
            stem=getattr(question, "stem"),
            options=getattr(question, "options", None) or [],
            point_ids=getattr(question, "point_ids", None) or [],
        )


class DiagnosticCardInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    diagnostic_test_id: str = Field(min_length=1)
    phase: Literal["basic"] = "basic"
    questions: list[DiagnosticQuestionInput] = Field(min_length=1)
    answers: dict = Field(default_factory=dict)
    stats: dict | None = None
    submitted_at: str | None = None
    origin: CardOrigin | None = None


class DiagnosticPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    phase: Literal["basic"]
    diagnostic_test_id: str
    questions: list[dict]
    answers: dict
    stats: dict | None = None
    submitted_at: str | None = None


class DiagnosticAction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action_id: Literal["submit"]
    label: str
    kind: Literal["primary"] = "primary"
    handler: Literal["server"] = "server"


class DiagnosticCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["card"] = "card"
    card_id: str = Field(default_factory=lambda: str(uuid4()))
    card_type: Literal["diagnostic_test"] = DIAGNOSTIC_TEST_CARD_TYPE
    card_version: Literal["1.0"] = DIAGNOSTIC_TEST_CARD_VERSION
    state: Literal["active", "completed"] = "active"
    payload: DiagnosticPayload
    actions: list[DiagnosticAction]
    meta: dict
    origin: CardOrigin


class QuestionGenerator:
    def generate_practice_card(self, data: QuestionInput) -> dict:
        return self.generate_question_card(data)

    def generate_review_card(self, data: QuestionInput) -> dict:
        return self.generate_question_card(data)

    def generate_question_card(self, data: QuestionInput) -> dict:
        card = QuestionCard(
            payload=self.question_payload(data),
            actions=[QuestionAction(action_id="submit", label="提交", kind="primary", handler="server")],
            meta={"source": "system", "journey": data.journey, "exam_code": data.exam_code},
            origin=data.origin or OriginAssembler.for_question(
                session_id=data.session_id,
                plan_task_id=data.plan_task_id,
                wrong_book_item_id=data.wrong_book_item_id,
                context=data.context,
            ),
        )
        return self._validated_question(card, include_review_placeholders=data.include_review_placeholders)

    def generate_submit_patch(self, data: QuestionSubmitPatchInput, *, current_card: dict | None = None) -> dict:
        submitted_at = data.submitted_at.isoformat() if isinstance(data.submitted_at, datetime) else data.submitted_at
        payload = {
            "submitted": True,
            "selected": data.selected,
            "correct": bool(data.correct),
            "correct_answer": data.correct_answer,
            "answer": data.correct_answer,
            "analysis": data.analysis,
            "time_spent_ms": int(data.time_spent_ms or 0),
            "submitted_at": submitted_at,
        }
        if data.mastered is not None:
            payload["mastered"] = bool(data.mastered)
        patch = {"state": "submitted", "payload": payload, "actions": [self.ask_agent_action()]}
        if current_card is not None:
            validate_card_patch(current_card, patch)
        return patch

    def generate_diagnostic_card(self, data: DiagnosticCardInput) -> dict:
        card = DiagnosticCard(
            payload=self.diagnostic_payload(data),
            actions=[DiagnosticAction(action_id="submit", label="提交诊断", kind="primary", handler="server")],
            meta={
                "source": "system",
                "journey": "journey_1_onboarding",
                "context": "diagnostic_inline",
                "exam_code": "408",
            },
            origin=data.origin or OriginAssembler.for_diagnostic(),
        )
        output = card.model_dump(mode="json", exclude_none=True)
        validate_card_part(output)
        return output

    def generate_diagnostic_completed_patch(
        self,
        data: DiagnosticCardInput,
        *,
        current_card: dict | None = None,
    ) -> dict:
        patch = {
            "state": "completed",
            "payload": self.diagnostic_payload(data).model_dump(mode="json", exclude_none=True),
            "actions": [],
        }
        if current_card is not None:
            validate_card_patch(current_card, patch)
        return patch

    @staticmethod
    def question_payload(data: QuestionInput) -> QuestionPayload:
        return QuestionPayload(
            context=data.context,
            mode=data.mode,
            session_id=data.session_id,
            plan_task_id=data.plan_task_id,
            wrong_book_item_id=data.wrong_book_item_id,
            sequence_number=data.sequence_number,
            total_questions=data.total_questions,
            question_uid=data.question_uid,
            exam_code=data.exam_code,
            section=str(data.section or "").upper(),
            title=data.title,
            stem=data.stem,
            options=data.options,
            point_ids=data.point_ids,
            previous_attempt=data.previous_attempt,
            submitted=False if data.include_review_placeholders else None,
            selected=None,
            correct=None,
            answer=None,
            correct_answer=None,
            analysis=None,
            time_spent_ms=None,
            mastered=None,
        )

    @staticmethod
    def diagnostic_question_payload(data: DiagnosticQuestionInput) -> dict:
        return data.model_dump(mode="json")

    @classmethod
    def diagnostic_payload(cls, data: DiagnosticCardInput) -> DiagnosticPayload:
        return DiagnosticPayload(
            phase=data.phase,
            diagnostic_test_id=data.diagnostic_test_id,
            questions=[cls.diagnostic_question_payload(question) for question in data.questions],
            answers=data.answers,
            stats=data.stats,
            submitted_at=data.submitted_at,
        )

    @staticmethod
    def ask_agent_action() -> dict:
        return {"action_id": "ask_agent", "label": "问 Agent", "kind": "secondary", "handler": "server"}

    @staticmethod
    def _validated_question(card: QuestionCard, *, include_review_placeholders: bool) -> dict:
        data = card.model_dump(mode="json")
        if not include_review_placeholders:
            for key in (
                "wrong_book_item_id",
                "previous_attempt",
                "submitted",
                "selected",
                "correct",
                "answer",
                "correct_answer",
                "analysis",
                "time_spent_ms",
                "mastered",
                "submitted_at",
            ):
                if data["payload"].get(key) is None:
                    data["payload"].pop(key, None)
        validate_card_part(data)
        return data
