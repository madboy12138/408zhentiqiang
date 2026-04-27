from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.cards.contracts import CardOrigin
from app.cards.plan_adjustment import PLAN_ADJUSTMENT_CARD_TYPE, PLAN_ADJUSTMENT_CARD_VERSION
from app.core.time import now_utc
from app.orchestrator.nodes.guard import validate_card_part, validate_card_patch
from app.services.plan.candidates import build_plan_candidate_source_explanation


PlanAdjustmentState = Literal["active", "completed"]


class PlanAdjustmentInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    candidates: list[dict] = Field(default_factory=list)
    governance_summary: dict = Field(default_factory=dict)
    focus_hint: bool = False
    updated_at: datetime | str | None = None
    origin: CardOrigin | None = None

    @property
    def state(self) -> PlanAdjustmentState:
        return "active" if self.candidates else "completed"


class PlanAdjustmentCandidateItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    candidate_id: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    source: str = Field(min_length=1)
    title: str = Field(min_length=1)
    target_date: str | None = None
    point_ids: list[str] = Field(default_factory=list)
    question_uids: list[str] = Field(default_factory=list)
    next_suggestion: str = ""
    primary_action_label: str = "加入计划"
    estimated_minutes_delta: int = 0
    affected_task_ids: list[str] = Field(default_factory=list)
    affected_task_titles: list[str] = Field(default_factory=list)
    metrics: dict = Field(default_factory=dict)
    is_group: bool = False
    child_candidate_ids: list[str] = Field(default_factory=list)
    group_key_type: str = ""
    group_key: str = ""
    primary_point_id: str = ""
    point_name: str = ""
    subject: str = ""
    chapter: str = ""
    source_breakdown: dict = Field(default_factory=dict)
    priority_score: int = 0
    explanation: str = ""


class PlanAdjustmentPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    pending_count: int = Field(ge=0)
    candidates: list[PlanAdjustmentCandidateItem] = Field(default_factory=list)
    governance_summary: dict = Field(default_factory=dict)
    source_explanation: dict | None = None
    updated_at: datetime | str


class PlanAdjustmentAction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action_id: Literal["adopt_plan_candidate", "dismiss_plan_candidate"]
    label: str
    kind: Literal["primary", "secondary"]
    handler: Literal["server"] = "server"


class PlanAdjustmentCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["card"] = "card"
    card_id: str = Field(default_factory=lambda: str(uuid4()))
    card_type: Literal["plan_adjustment_card"] = PLAN_ADJUSTMENT_CARD_TYPE
    card_version: Literal["1.0"] = PLAN_ADJUSTMENT_CARD_VERSION
    state: PlanAdjustmentState
    focus_hint: bool = False
    payload: PlanAdjustmentPayload
    actions: list[PlanAdjustmentAction]
    meta: dict
    origin: CardOrigin


class PlanAdjustmentGenerator:
    def generate_card(self, data: PlanAdjustmentInput) -> dict:
        card = PlanAdjustmentCard(
            state=data.state,
            focus_hint=bool(data.focus_hint),
            payload=self.payload(data),
            actions=self.actions(data.state),
            meta={"source": "system", "journey": "journey_plan_adjustment_center"},
            origin=data.origin or CardOrigin(type="analytical", refs=[], label="待确认计划建议"),
        )
        return self._validated(card)

    def generate_patch(self, data: PlanAdjustmentInput, *, current_card: dict | None = None) -> dict:
        origin = data.origin or CardOrigin(type="analytical", refs=[], label="待确认计划建议")
        patch = {
            "state": data.state,
            "focus_hint": bool(data.focus_hint),
            "payload": self.payload(data).model_dump(mode="json"),
            "actions": [action.model_dump(mode="json") for action in self.actions(data.state)],
            "origin": origin.model_dump(mode="json", exclude_none=True),
        }
        if current_card is not None:
            validate_card_patch(current_card, patch)
        return patch

    @staticmethod
    def payload(data: PlanAdjustmentInput) -> PlanAdjustmentPayload:
        return PlanAdjustmentPayload(
            pending_count=len(data.candidates),
            candidates=[
                PlanAdjustmentCandidateItem.model_validate(
                    {
                        "candidate_id": str(candidate.get("candidate_id") or ""),
                        "kind": str(candidate.get("kind") or ""),
                        "source": str(candidate.get("source") or ""),
                        "title": str(candidate.get("title") or "复习本次错题"),
                        "target_date": candidate.get("target_date"),
                        "point_ids": [str(item) for item in candidate.get("point_ids") or []],
                        "question_uids": [str(item) for item in candidate.get("question_uids") or []],
                        "next_suggestion": str(candidate.get("next_suggestion") or ""),
                        "primary_action_label": str(candidate.get("primary_action_label") or "加入计划"),
                        "estimated_minutes_delta": int(candidate.get("estimated_minutes_delta") or 0),
                        "affected_task_ids": [str(item) for item in candidate.get("affected_task_ids") or []],
                        "affected_task_titles": [str(item) for item in candidate.get("affected_task_titles") or []],
                        "metrics": candidate.get("metrics") if isinstance(candidate.get("metrics"), dict) else {},
                        "is_group": bool(candidate.get("is_group")),
                        "child_candidate_ids": [str(item) for item in candidate.get("child_candidate_ids") or []],
                        "group_key_type": str(candidate.get("group_key_type") or ""),
                        "group_key": str(candidate.get("group_key") or ""),
                        "primary_point_id": str(candidate.get("primary_point_id") or ""),
                        "point_name": str(candidate.get("point_name") or ""),
                        "subject": str(candidate.get("subject") or ""),
                        "chapter": str(candidate.get("chapter") or ""),
                        "source_breakdown": candidate.get("source_breakdown") if isinstance(candidate.get("source_breakdown"), dict) else {},
                        "priority_score": int(candidate.get("priority_score") or 0),
                        "explanation": str(candidate.get("explanation") or ""),
                    }
                )
                for candidate in data.candidates
            ],
            governance_summary=dict(data.governance_summary or {}),
            source_explanation=build_plan_candidate_source_explanation(data.governance_summary),
            updated_at=data.updated_at or now_utc(),
        )

    @staticmethod
    def actions(state: PlanAdjustmentState) -> list[PlanAdjustmentAction]:
        if state != "active":
            return []
        return [
            PlanAdjustmentAction(
                action_id="adopt_plan_candidate",
                label="加入计划",
                kind="primary",
                handler="server",
            ),
            PlanAdjustmentAction(
                action_id="dismiss_plan_candidate",
                label="忽略",
                kind="secondary",
                handler="server",
            ),
        ]

    @staticmethod
    def _validated(card: PlanAdjustmentCard) -> dict:
        data = card.model_dump(mode="json")
        validate_card_part(data)
        return data
