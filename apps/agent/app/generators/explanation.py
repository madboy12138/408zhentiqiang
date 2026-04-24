from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel, ConfigDict, Field

from app.cards.concept_explanation_card import CONCEPT_EXPLANATION_CARD_TYPE, CONCEPT_EXPLANATION_CARD_VERSION
from app.cards.contracts import CardOrigin
from app.orchestrator.nodes.guard import validate_card_part
from app.orchestrator.origin_assembler import OriginAssembler


# Hard data such as point_id, subject, chapter, alignment, and origin is injected by services;
# model-generated text must not write system_fields. RetrospectiveGenerator uses the same pattern.
ConceptSubject = Literal["DS", "CO", "OS", "CN"]


class ExplanationInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    concept_explanation_id: str = Field(min_length=1)
    point_id: str = Field(min_length=1, max_length=64)
    point_name: str = Field(min_length=1, max_length=128)
    subject: ConceptSubject
    chapter: str | None = Field(default=None, max_length=64)
    in_today_plan: bool = False
    alignment: str = Field(min_length=1, max_length=64)
    explanation_md: str = Field(min_length=1)
    generated_at: datetime | str | None = None
    is_shared: bool = True
    related_questions: list[dict] = Field(default_factory=list)
    origin: CardOrigin | None = None
    source_card_id: str | None = None
    trigger: Literal["inline_ask", "direct_request", "related_practice"] = "direct_request"


class ExplanationPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    concept_explanation_id: str
    point_id: str
    point_name: str
    subject: ConceptSubject
    chapter: str | None = None
    in_today_plan: bool = False
    alignment: str
    explanation_md: str
    generated_at: str | None = None
    is_shared: bool = True
    related_questions: list[dict] = Field(default_factory=list)


class ExplanationAction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action_id: Literal["mark_helpful", "practice_with_concept"]
    label: str
    kind: Literal["primary", "secondary"] = "secondary"
    handler: Literal["server", "client"] = "client"
    disabled: bool = False
    disabled_reason: str | None = None


class ExplanationCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["card"] = "card"
    card_id: str
    card_type: Literal["concept_explanation_card"] = CONCEPT_EXPLANATION_CARD_TYPE
    card_version: Literal["1.0"] = CONCEPT_EXPLANATION_CARD_VERSION
    state: Literal["active"] = "active"
    payload: ExplanationPayload
    actions: list[ExplanationAction]
    meta: dict
    origin: CardOrigin


class ExplanationGenerator:
    def generate_card(self, data: ExplanationInput) -> dict:
        origin = data.origin or OriginAssembler.for_concept_explanation(
            concept_point_id=data.point_id,
            source_card_id=data.source_card_id,
            trigger=data.trigger,
        )
        card = ExplanationCard(
            card_id=self.card_id(data.concept_explanation_id),
            payload=self.payload(data),
            actions=self.actions(),
            meta={"source": "system", "journey": "journey_12_ad_hoc_learning"},
            origin=origin,
        )
        return self._validated(card)

    @staticmethod
    def card_id(concept_explanation_id: str) -> str:
        return str(uuid5(NAMESPACE_URL, f"kaoyan-agent/concept-explanation-card/{concept_explanation_id}"))

    @classmethod
    def payload(cls, data: ExplanationInput) -> ExplanationPayload:
        return ExplanationPayload(
            concept_explanation_id=data.concept_explanation_id,
            point_id=data.point_id,
            point_name=data.point_name,
            subject=data.subject,
            chapter=data.chapter,
            in_today_plan=bool(data.in_today_plan),
            alignment=data.alignment,
            explanation_md=data.explanation_md,
            generated_at=cls._serialize_generated_at(data.generated_at),
            is_shared=bool(data.is_shared),
            related_questions=data.related_questions,
        )

    @staticmethod
    def actions() -> list[ExplanationAction]:
        return [
            ExplanationAction(
                action_id="mark_helpful",
                label="有帮助",
                kind="secondary",
                handler="client",
            ),
            ExplanationAction(
                action_id="practice_with_concept",
                label="刷 3 题巩固",
                kind="primary",
                handler="server",
                disabled=True,
                disabled_reason="Slice 10 上线后启用",
            ),
        ]

    @staticmethod
    def direct_request_origin(label: str = "用户直接请求概念讲解") -> CardOrigin:
        return CardOrigin(type=None, refs=[], label=label)

    @staticmethod
    def _serialize_generated_at(value: datetime | str | None) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            return value
        return value.isoformat()

    @staticmethod
    def _validated(card: ExplanationCard) -> dict:
        data = card.model_dump(mode="json")
        validate_card_part(data)
        return data
