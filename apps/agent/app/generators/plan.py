from __future__ import annotations

from datetime import date
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.cards.contracts import CardOrigin
from app.cards.plan_card import (
    PLAN_CARD_DEFAULT_CONFIDENCE,
    PLAN_CARD_DEFAULT_MODE,
    PLAN_CARD_DEFAULT_SCOPE,
    PLAN_CARD_TYPE,
    PLAN_CARD_VERSION,
)
from app.orchestrator.nodes.guard import validate_card_part
from app.orchestrator.origin_assembler import OriginAssembler


PlanMode = Literal["long_term", "weekly", "mid_term", "today"]
PlanScope = Literal["user", "goal", "subject"]
PlanConfidenceLevel = Literal["high", "medium", "low"]
PlanCardState = Literal["pending", "active", "completed", "error", "failed"]
PlanTaskStatus = Literal["pending", "in_progress", "done", "skipped", "rolled_over"]


class PendingPlanInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    generation_id: str = Field(min_length=1)
    diagnostic_test_id: str | None = None
    mode: PlanMode = PLAN_CARD_DEFAULT_MODE
    scope: PlanScope = PLAN_CARD_DEFAULT_SCOPE
    confidence_level: PlanConfidenceLevel = PLAN_CARD_DEFAULT_CONFIDENCE
    rationale: str = Field(default="正在生成本周计划", min_length=1, max_length=240)
    is_first_plan: bool = False
    previous_plan_id: str | None = None
    origin: CardOrigin | None = None


class PlanTaskInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1)
    date: date
    section: str = Field(min_length=1, max_length=16)
    task_type: str = Field(min_length=1, max_length=16)
    exam_code: str | None = Field(default=None, max_length=16)
    mock_exam_year: int | None = Field(default=None, ge=2000, le=2100)
    title: str = Field(min_length=1, max_length=160)
    estimated_minutes: int = Field(ge=0, le=240)
    point_ids: list[str] = Field(default_factory=list)
    narrative: str | None = Field(default=None, max_length=300)
    sort_order: int = Field(default=0, ge=0)
    status: PlanTaskStatus = "pending"
    completed: bool = False

    @classmethod
    def from_record(cls, record: Any) -> "PlanTaskInput":
        status = str(getattr(record, "status", "") or "").strip()
        completed_at = getattr(record, "completed_at", None)
        skipped_at = getattr(record, "skipped_at", None)
        if status not in {"pending", "in_progress", "done", "skipped", "rolled_over"}:
            if completed_at is not None:
                status = "done"
            elif skipped_at is not None:
                status = "skipped"
            else:
                status = "pending"
        return cls(
            id=str(getattr(record, "id")),
            date=getattr(record, "date"),
            section=str(getattr(record, "section")),
            task_type=str(getattr(record, "task_type")),
            exam_code=getattr(record, "exam_code", None),
            mock_exam_year=getattr(record, "mock_exam_year", None),
            title=str(getattr(record, "title")),
            estimated_minutes=int(getattr(record, "estimated_minutes")),
            point_ids=[str(item) for item in (getattr(record, "point_ids", None) or [])],
            narrative=getattr(record, "narrative", None),
            sort_order=int(getattr(record, "sort_order", 0) or 0),
            status=status,
            completed=bool(status == "done" or getattr(record, "completed", False) or completed_at),
        )


class PlanPhaseInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    phase_id: Literal["foundation", "intensive", "sprint"]
    phase_name: str = Field(min_length=1, max_length=16)
    start_date: date
    end_date: date
    primary_subjects: list[Literal["DS", "OS", "CN", "CO"]] = Field(default_factory=list, max_length=4)
    goals: list[str] = Field(default_factory=list, max_length=5)
    key_milestones: list[str] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def valid_range_must_be_ordered(self) -> "PlanPhaseInput":
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date")
        return self


class PlanCardInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    plan_id: str | None = Field(default=None, min_length=1)
    valid_from: date
    valid_to: date
    is_active: bool = False
    state: PlanCardState | None = None
    mode: PlanMode = PLAN_CARD_DEFAULT_MODE
    scope: PlanScope = PLAN_CARD_DEFAULT_SCOPE
    confidence_level: PlanConfidenceLevel = PLAN_CARD_DEFAULT_CONFIDENCE
    rationale: str | None = Field(default=None, max_length=240)
    tasks: list[PlanTaskInput] = Field(default_factory=list)
    phases: list[PlanPhaseInput] = Field(default_factory=list)
    is_first_plan: bool = False
    is_template: bool = False
    rollover: dict | None = None
    diagnostic_test_id: str | None = None
    previous_plan_id: str | None = None
    origin: CardOrigin | None = None

    @model_validator(mode="after")
    def valid_range_must_be_ordered(self) -> "PlanCardInput":
        if self.valid_to < self.valid_from:
            raise ValueError("valid_to cannot be earlier than valid_from")
        if self.mode != "long_term" and not self.plan_id:
            raise ValueError("plan_id is required for weekly plan cards")
        if self.mode == "long_term" and len(self.phases) != 3:
            raise ValueError("long_term plan cards require exactly 3 phases")
        return self


class PlanErrorPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    code: str | None = None
    message: str | None = None


class PlanGenerationResultPatchInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    generation_id: str = Field(min_length=1)
    plan_id: str | None = None
    diagnostic_test_id: str | None = None
    valid_from: date
    valid_to: date
    mode: PlanMode = PLAN_CARD_DEFAULT_MODE
    scope: PlanScope = PLAN_CARD_DEFAULT_SCOPE
    confidence_level: PlanConfidenceLevel = PLAN_CARD_DEFAULT_CONFIDENCE
    rationale: str = Field(min_length=1, max_length=240)
    tasks: list[PlanTaskInput] = Field(default_factory=list)
    phases: list[PlanPhaseInput] = Field(default_factory=list)
    error: PlanErrorPayload | None = None
    state: Literal["active", "completed"] = "active"
    is_template: bool = False
    rollover: dict | None = None
    previous_plan_id: str | None = None
    origin: CardOrigin | None = None

    @model_validator(mode="after")
    def valid_range_must_be_ordered(self) -> "PlanGenerationResultPatchInput":
        if self.valid_to < self.valid_from:
            raise ValueError("valid_to cannot be earlier than valid_from")
        if self.mode == "long_term" and self.error is None and len(self.phases) != 3:
            raise ValueError("successful long_term patches require exactly 3 phases")
        return self


class PlanTaskPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    date: date
    section: str
    task_type: str
    exam_code: str | None = None
    mock_exam_year: int | None = None
    title: str
    estimated_minutes: int
    point_ids: list[str] = Field(default_factory=list)
    narrative: str | None = None
    sort_order: int = 0
    status: PlanTaskStatus = "pending"
    completed: bool = False


class PlanPhasePayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    phase_id: Literal["foundation", "intensive", "sprint"]
    phase_name: str
    start_date: date
    end_date: date
    primary_subjects: list[str] = Field(default_factory=list)
    goals: list[str] = Field(default_factory=list)
    key_milestones: list[str] = Field(default_factory=list)


class PlanCardPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    mode: PlanMode = PLAN_CARD_DEFAULT_MODE
    scope: PlanScope = PLAN_CARD_DEFAULT_SCOPE
    diagnostic_test_id: str | None = None
    generation_id: str | None = None
    plan_id: str | None = None
    valid_from: date | None = None
    valid_to: date | None = None
    confidence_level: PlanConfidenceLevel = PLAN_CARD_DEFAULT_CONFIDENCE
    rationale: str
    tasks: list[PlanTaskPayload] | None = None
    phases: list[PlanPhasePayload] | None = None
    error: PlanErrorPayload | None = None
    adopted_at: str | None = None
    is_template: bool = False
    rollover: dict | None = None

    @model_validator(mode="after")
    def valid_range_must_be_ordered(self) -> "PlanCardPayload":
        if self.valid_from is not None and self.valid_to is not None and self.valid_to < self.valid_from:
            raise ValueError("valid_to cannot be earlier than valid_from")
        if self.mode == "long_term":
            if self.phases is None:
                raise ValueError("long_term payload requires phases")
            if self.tasks:
                raise ValueError("long_term payload must not contain tasks")
        elif self.tasks is None:
            raise ValueError("weekly payload requires tasks")
        return self


class PlanCardAction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action_id: Literal["adopt", "regenerate", "start_task", "request_adjust", "set_task_status", "rollover_decision"]
    label: str
    kind: Literal["primary", "secondary", "ghost"] = "secondary"
    handler: Literal["server", "client"] = "server"


class PlanCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["card"] = "card"
    card_id: str = Field(default_factory=lambda: str(uuid4()))
    card_type: Literal["plan_card"] = PLAN_CARD_TYPE
    card_version: Literal["1.0"] = PLAN_CARD_VERSION
    state: PlanCardState
    payload: PlanCardPayload
    actions: list[PlanCardAction]
    meta: dict
    origin: CardOrigin


class PlanGenerator:
    def generate_pending_card(self, data: PendingPlanInput) -> dict:
        is_long_term = data.mode == "long_term"
        payload = PlanCardPayload(
            mode=data.mode,
            scope=data.scope,
            diagnostic_test_id=data.diagnostic_test_id,
            generation_id=data.generation_id,
            confidence_level=data.confidence_level,
            rationale=data.rationale,
            tasks=None if is_long_term else [],
            phases=[] if is_long_term else None,
        )
        card = PlanCard(
            state="pending",
            payload=payload,
            actions=[] if is_long_term else [self.regenerate_action()],
            meta=self.meta(is_first_plan=data.is_first_plan),
            origin=data.origin or OriginAssembler.for_plan(
                diagnostic_test_id=data.diagnostic_test_id,
                previous_plan_id=data.previous_plan_id,
                is_first_plan=data.is_first_plan,
            ),
        )
        return self._validated(card, force_diagnostic_test_id=True)

    def generate_plan_card(self, data: PlanCardInput) -> dict:
        is_long_term = data.mode == "long_term"
        rationale = data.rationale or ("已生成长期备考路径。" if is_long_term else "已生成本周学习计划。")
        payload = PlanCardPayload(
            mode=data.mode,
            scope=data.scope,
            plan_id=data.plan_id,
            valid_from=data.valid_from,
            valid_to=data.valid_to,
            confidence_level=data.confidence_level,
            rationale=rationale,
            tasks=None if is_long_term else [self.serialize_task(task) for task in data.tasks],
            phases=[self.serialize_phase(phase) for phase in data.phases] if is_long_term else None,
            is_template=data.is_template,
            rollover=data.rollover,
        )
        state = data.state or ("completed" if data.is_active else "active")
        card = PlanCard(
            state=state,
            payload=payload,
            actions=[]
            if is_long_term
            else self.management_actions()
            if data.is_active
            else self.active_actions(plan_available=True),
            meta=self.meta(is_first_plan=data.is_first_plan),
            origin=data.origin or OriginAssembler.for_plan(
                diagnostic_test_id=data.diagnostic_test_id,
                previous_plan_id=data.previous_plan_id,
                is_first_plan=data.is_first_plan,
            ),
        )
        return self._validated(card)

    def generate_result_patch(self, data: PlanGenerationResultPatchInput) -> dict:
        is_long_term = data.mode == "long_term"
        payload = PlanCardPayload(
            mode=data.mode,
            scope=data.scope,
            diagnostic_test_id=data.diagnostic_test_id,
            generation_id=data.generation_id,
            plan_id=data.plan_id,
            valid_from=data.valid_from,
            valid_to=data.valid_to,
            confidence_level=data.confidence_level,
            rationale=data.rationale,
            tasks=None if is_long_term else [self.serialize_task(task) for task in data.tasks],
            phases=[self.serialize_phase(phase) for phase in data.phases] if is_long_term else None,
            error=data.error,
            is_template=data.is_template,
            rollover=data.rollover,
        )
        payload_data = self._payload_data(payload)
        payload_data["error"] = data.error.model_dump(mode="json") if data.error is not None else None
        return {
            "state": data.state,
            "payload": payload_data,
            "actions": []
            if is_long_term
            else self.management_actions()
            if data.state == "completed" and data.plan_id is not None
            else self.active_actions(plan_available=data.plan_id is not None),
        }

    def generate_pending_patch(self, data: PendingPlanInput, *, clear_plan_fields: bool = False) -> dict:
        is_long_term = data.mode == "long_term"
        payload = PlanCardPayload(
            mode=data.mode,
            scope=data.scope,
            diagnostic_test_id=data.diagnostic_test_id,
            generation_id=data.generation_id,
            confidence_level=data.confidence_level,
            rationale=data.rationale,
            tasks=None if is_long_term else [],
            phases=[] if is_long_term else None,
        )
        payload_data = self._payload_data(payload, force_diagnostic_test_id=True)
        if clear_plan_fields:
            payload_data.update({"plan_id": None, "valid_from": None, "valid_to": None, "error": None})
        return {
            "state": "pending",
            "payload": payload_data,
            "actions": [] if is_long_term else [self.regenerate_action()],
        }

    @staticmethod
    def regenerate_action() -> dict:
        return {"action_id": "regenerate", "label": "重新生成", "kind": "secondary", "handler": "server"}

    def active_actions(self, *, plan_available: bool = True) -> list[dict]:
        if not plan_available:
            return [self.regenerate_action()]
        return [
            {"action_id": "adopt", "label": "采纳计划", "kind": "primary", "handler": "server"},
            self.regenerate_action(),
            *self.management_actions(),
        ]

    @staticmethod
    def management_actions() -> list[dict]:
        return [
            {"action_id": "set_task_status", "label": "更新任务状态", "kind": "secondary", "handler": "server"},
            {"action_id": "rollover_decision", "label": "处理补做任务", "kind": "secondary", "handler": "server"},
        ]

    @staticmethod
    def meta(*, is_first_plan: bool = False) -> dict:
        meta: dict = {"source": "system", "journey": "journey_1_onboarding", "exam_code": "408"}
        if is_first_plan:
            meta["is_first_plan"] = True
        return meta

    @staticmethod
    def serialize_task(task: PlanTaskInput | dict) -> dict:
        task_input = task if isinstance(task, PlanTaskInput) else PlanTaskInput.model_validate(task)
        return PlanTaskPayload(**task_input.model_dump(mode="python")).model_dump(mode="json")

    @staticmethod
    def serialize_phase(phase: PlanPhaseInput | dict) -> dict:
        phase_input = phase if isinstance(phase, PlanPhaseInput) else PlanPhaseInput.model_validate(phase)
        return PlanPhasePayload(**phase_input.model_dump(mode="python")).model_dump(mode="json")

    @classmethod
    def _validated(cls, card: PlanCard, *, force_diagnostic_test_id: bool = False) -> dict:
        data = card.model_dump(mode="json", exclude_none=True)
        data["payload"] = cls._payload_data(card.payload, force_diagnostic_test_id=force_diagnostic_test_id)
        validate_card_part(data)
        return data

    @staticmethod
    def _payload_data(payload: PlanCardPayload, *, force_diagnostic_test_id: bool = False) -> dict:
        data = payload.model_dump(mode="json", exclude_none=True)
        if payload.tasks is not None:
            data["tasks"] = [task.model_dump(mode="json") for task in payload.tasks]
        if payload.phases is not None:
            data["phases"] = [phase.model_dump(mode="json") for phase in payload.phases]
        if force_diagnostic_test_id:
            data["diagnostic_test_id"] = payload.diagnostic_test_id
        return data
