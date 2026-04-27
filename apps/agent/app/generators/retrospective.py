from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.cards.contracts import CardOrigin
from app.cards.daily_retrospective import DAILY_RETROSPECTIVE_CARD_TYPE, DAILY_RETROSPECTIVE_CARD_VERSION
from app.orchestrator.nodes.guard import validate_card_part, validate_card_patch, validate_card_payload
from app.orchestrator.origin_assembler import OriginAssembler
from app.services.plan.candidates import build_plan_candidate_source_explanation


SUMMARY_ERROR_KEY = "_error"
RetrospectiveState = Literal["pending", "active", "completed"]


class RetrospectiveInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    retrospective_id: str = Field(min_length=1)
    local_date: date | str
    status: RetrospectiveState
    total_minutes: int = Field(default=0, ge=0)
    activity_count: int = Field(default=0, ge=0)
    plan_completion_rate: float = Field(default=0.0, ge=0)
    plan_tasks_snapshot: list[dict] = Field(default_factory=list)
    evidence: dict = Field(default_factory=dict)
    deviation: dict = Field(default_factory=dict)
    mastery: dict = Field(default_factory=dict)
    wrong_book: dict = Field(default_factory=dict)
    streak: dict = Field(default_factory=dict)
    agent_summary: dict | None = None
    next_day_suggestions: list[str] = Field(default_factory=list)
    plan_adjustment_candidates: list[dict] = Field(default_factory=list)
    plan_adjustment_governance: dict = Field(default_factory=dict)
    user_reflection_text: str | None = None
    next_plan_tasks_added: int = Field(default=0, ge=0)
    next_plan_generated_at: datetime | str | None = None
    session_ids: list[str] = Field(default_factory=list)
    plan_task_ids: list[str] = Field(default_factory=list)
    origin: CardOrigin | None = None

    @classmethod
    def from_record(cls, row: Any) -> "RetrospectiveInput":
        agent_summary, _summary_error = RetrospectiveGenerator.summary_and_error(
            getattr(row, "agent_summary_json", None)
        )
        return cls(
            retrospective_id=str(getattr(row, "id")),
            local_date=getattr(row, "local_date"),
            status=str(getattr(row, "status")),
            total_minutes=int(getattr(row, "total_minutes", 0) or 0),
            activity_count=int(getattr(row, "activity_count", 0) or 0),
            plan_completion_rate=float(getattr(row, "plan_completion_rate", 0.0) or 0.0),
            plan_tasks_snapshot=getattr(row, "plan_tasks_snapshot_json", None) or [],
            evidence=getattr(row, "evidence_json", None) or {},
            deviation=getattr(row, "alignment_breakdown_json", None) or {},
            mastery=getattr(row, "mastery_delta_json", None) or {},
            wrong_book=getattr(row, "wrong_book_delta_json", None) or {},
            streak=getattr(row, "streak_snapshot_json", None) or {},
            agent_summary=agent_summary,
            next_day_suggestions=getattr(row, "next_day_suggestions_json", None) or [],
            user_reflection_text=getattr(row, "user_reflection_text", None),
            next_plan_tasks_added=int(getattr(row, "next_plan_tasks_added", 0) or 0),
            next_plan_generated_at=getattr(row, "next_plan_generated_at", None),
        )


class RetrospectivePayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    retrospective_id: str
    local_date: date | str
    status: RetrospectiveState
    summary_error: str | None = None
    segments: dict
    agent_summary: dict | None = None
    plan_adjustment_source_explanation: dict | None = None
    next_day_suggestions: list[str] = Field(default_factory=list)
    plan_adjustment_candidates: list[dict] = Field(default_factory=list)
    plan_adjustment_governance: dict = Field(default_factory=dict)
    user_reflection_text: str | None = None
    next_plan_summary: dict | None = None


class RetrospectiveAction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action_id: Literal[
        "generate_next_day_plan",
        "skip_next_plan",
        "add_reflection",
        "adopt_plan_candidate",
        "dismiss_plan_candidate",
    ]
    label: str
    kind: Literal["primary", "secondary", "ghost"]
    handler: Literal["server"] = "server"


class RetrospectiveCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["card"] = "card"
    card_id: str = Field(default_factory=lambda: str(uuid4()))
    card_type: Literal["daily_retrospective"] = DAILY_RETROSPECTIVE_CARD_TYPE
    card_version: Literal["1.0"] = DAILY_RETROSPECTIVE_CARD_VERSION
    state: RetrospectiveState
    payload: RetrospectivePayload
    actions: list[RetrospectiveAction]
    meta: dict
    origin: CardOrigin


class RetrospectiveGenerator:
    def generate_card(self, data: RetrospectiveInput, *, summary_error: str | None = None) -> dict:
        card = RetrospectiveCard(
            state=data.status,
            payload=self.payload(data, summary_error=summary_error),
            actions=self.actions(data.status, has_plan_candidates=bool(data.plan_adjustment_candidates)),
            meta={"source": "system", "journey": "journey_8_daily_retrospective"},
            origin=data.origin or OriginAssembler.for_retrospective(
                retrospective_id=data.retrospective_id,
                session_ids=list(data.session_ids),
                plan_task_ids=list(data.plan_task_ids),
            ),
        )
        return self._validated(card)

    def generate_summary_patch(
        self,
        *,
        summary: dict,
        suggestions: list[str],
        error_message: str | None,
        plan_adjustment_candidates: list[dict] | None = None,
        plan_adjustment_governance: dict | None = None,
        current_card: dict | None = None,
    ) -> dict:
        candidates = list(plan_adjustment_candidates or [])
        payload = {
            "status": "active",
            "agent_summary": summary,
            "plan_adjustment_source_explanation": build_plan_candidate_source_explanation(plan_adjustment_governance),
            "next_day_suggestions": suggestions,
            "plan_adjustment_candidates": candidates,
            "plan_adjustment_governance": dict(plan_adjustment_governance or {}),
            "summary_error": error_message,
        }
        patch = {
            "state": "active",
            "payload": payload,
            "actions": [
                action.model_dump(mode="json")
                for action in self.actions("active", has_plan_candidates=bool(candidates))
            ],
        }
        if current_card is not None:
            validate_card_patch(current_card, patch)
        return patch

    def generate_plan_candidates_patch(
        self,
        *,
        plan_adjustment_candidates: list[dict],
        plan_adjustment_governance: dict | None = None,
        current_card: dict | None = None,
    ) -> dict:
        patch = {
            "payload": {
                "plan_adjustment_candidates": list(plan_adjustment_candidates or []),
                "plan_adjustment_governance": dict(plan_adjustment_governance or {}),
                "plan_adjustment_source_explanation": build_plan_candidate_source_explanation(plan_adjustment_governance),
            },
            "actions": [
                action.model_dump(mode="json")
                for action in self.actions("active", has_plan_candidates=bool(plan_adjustment_candidates))
            ],
        }
        if current_card is not None:
            validate_card_patch(current_card, patch)
        return patch

    def generate_reflection_patch(self, text: str, *, current_card: dict | None = None) -> dict:
        patch = {"payload": {"user_reflection_text": text}}
        if current_card is not None:
            validate_card_patch(current_card, patch)
        return patch

    def generate_completed_patch(self, *, current_card: dict | None = None) -> dict:
        patch = {"state": "completed", "actions": [], "payload": {"status": "completed"}}
        if current_card is not None:
            validate_card_patch(current_card, patch)
        return patch

    def generate_next_plan_completed_patch(
        self,
        *,
        tasks_added: int,
        rolled_count: int,
        current_card: dict | None = None,
    ) -> dict:
        patch = {
            "state": "completed",
            "actions": [],
            "payload": {
                "status": "completed",
                "next_plan_summary": {
                    "tasks_added": int(tasks_added or 0),
                    "rolled_from_yesterday": int(rolled_count or 0),
                },
            },
        }
        if current_card is not None:
            validate_card_patch(current_card, patch)
        return patch

    @classmethod
    def payload(cls, data: RetrospectiveInput, *, summary_error: str | None = None) -> RetrospectivePayload:
        return RetrospectivePayload(
            retrospective_id=data.retrospective_id,
            local_date=data.local_date,
            status=data.status,
            summary_error=summary_error,
            segments={
                "header": {
                    "total_minutes": int(data.total_minutes or 0),
                    "activity_count": int(data.activity_count or 0),
                },
                "plan_completion": {
                    "rate": float(data.plan_completion_rate or 0.0),
                    "tasks": data.plan_tasks_snapshot,
                },
                "evidence": data.evidence,
                "deviation": data.deviation,
                "mastery": data.mastery,
                "wrong_book": data.wrong_book,
                "streak": data.streak,
            },
            agent_summary=data.agent_summary,
            plan_adjustment_source_explanation=build_plan_candidate_source_explanation(data.plan_adjustment_governance),
            next_day_suggestions=data.next_day_suggestions,
            plan_adjustment_candidates=data.plan_adjustment_candidates,
            plan_adjustment_governance=data.plan_adjustment_governance,
            user_reflection_text=data.user_reflection_text,
            next_plan_summary=cls.next_plan_summary(data),
        )

    @staticmethod
    def actions(state: RetrospectiveState, *, has_plan_candidates: bool = False) -> list[RetrospectiveAction]:
        if state != "active":
            return []
        actions = [
            RetrospectiveAction(
                action_id="generate_next_day_plan",
                label="生成明日计划",
                kind="primary",
                handler="server",
            ),
            RetrospectiveAction(
                action_id="skip_next_plan",
                label="自己调",
                kind="secondary",
                handler="server",
            ),
            RetrospectiveAction(
                action_id="add_reflection",
                label="补一段反思",
                kind="ghost",
                handler="server",
            ),
        ]
        if has_plan_candidates:
            actions.extend(
                [
                    RetrospectiveAction(
                        action_id="adopt_plan_candidate",
                        label="加入计划",
                        kind="primary",
                        handler="server",
                    ),
                    RetrospectiveAction(
                        action_id="dismiss_plan_candidate",
                        label="忽略建议",
                        kind="secondary",
                        handler="server",
                    ),
                ]
            )
        return actions

    @staticmethod
    def summary_and_error(agent_summary_json: dict | None) -> tuple[dict | None, str | None]:
        if not isinstance(agent_summary_json, dict):
            return None, None
        summary = {key: agent_summary_json.get(key) for key in ("affirmation", "issue", "suggestion")}
        if not any(summary.values()):
            summary = None
        error = agent_summary_json.get(SUMMARY_ERROR_KEY)
        if isinstance(error, dict):
            return summary, str(error.get("message") or error.get("code") or "")
        return summary, None

    @staticmethod
    def next_plan_summary(data: RetrospectiveInput) -> dict | None:
        if data.next_plan_generated_at is None:
            return None
        generated_at = data.next_plan_generated_at
        if isinstance(generated_at, datetime):
            generated_at = generated_at.isoformat()
        return {"tasks_added": int(data.next_plan_tasks_added or 0), "generated_at": generated_at}

    @staticmethod
    def reject_llm_system_field_payload(payload: dict) -> None:
        validate_card_payload("daily_retrospective", payload, source="llm")

    @staticmethod
    def _validated(card: RetrospectiveCard) -> dict:
        data = card.model_dump(mode="json")
        validate_card_part(data)
        return data
