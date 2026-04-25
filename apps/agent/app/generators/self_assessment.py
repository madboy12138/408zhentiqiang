from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.cards.contracts import CardOrigin
from app.cards.self_assessment import (
    SECTIONS,
    SELF_ASSESSMENT_CARD_TYPE,
    SELF_ASSESSMENT_CARD_VERSION,
    SELF_ASSESSMENT_EXAM_CODE,
    SectionCode,
    SelfAssessmentLevel,
)
from app.orchestrator.nodes.guard import validate_card_part, validate_card_patch
from app.orchestrator.origin_assembler import OriginAssembler


SelfAssessmentCardState = Literal["active", "completed"]


class SelfAssessmentRowInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    section: SectionCode
    level: SelfAssessmentLevel
    notes: str | None = Field(default=None, max_length=500)
    submitted_at: datetime | str | None = None
    self_assessment_id: str | None = None

    @classmethod
    def from_record(cls, record: Any) -> "SelfAssessmentRowInput":
        return cls(
            section=getattr(record, "section"),
            level=getattr(record, "self_level"),
            notes=getattr(record, "notes", None),
            submitted_at=getattr(record, "submitted_at", None),
            self_assessment_id=str(getattr(record, "id")),
        )


class SelfAssessmentInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    rows: list[SelfAssessmentRowInput] = Field(default_factory=list)
    exam_code: str = SELF_ASSESSMENT_EXAM_CODE
    source: Literal["onboarding", "profile_update"] = "onboarding"
    origin: CardOrigin | None = None


class CompletedSelfAssessmentInput(SelfAssessmentInput):
    @model_validator(mode="after")
    def require_all_sections(self) -> "CompletedSelfAssessmentInput":
        provided = {row.section for row in self.rows}
        missing = set(SECTIONS) - provided
        if missing:
            raise ValueError(f"missing sections: {','.join(sorted(missing))}")
        return self


class SelfAssessmentEntryPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    level: SelfAssessmentLevel
    notes: str | None = None


class SelfAssessmentPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    subjects: list[str]
    entries: dict[SectionCode, SelfAssessmentEntryPayload]
    submitted_at: str | None = None
    self_assessment_id: str | None = None


class SelfAssessmentAction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action_id: Literal["submit"]
    label: str
    kind: Literal["primary"] = "primary"
    handler: Literal["server"] = "server"


class SelfAssessmentCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["card"] = "card"
    card_id: str = Field(default_factory=lambda: str(uuid4()))
    card_type: Literal["self_assessment"] = SELF_ASSESSMENT_CARD_TYPE
    card_version: Literal["1.0"] = SELF_ASSESSMENT_CARD_VERSION
    state: SelfAssessmentCardState
    payload: SelfAssessmentPayload
    actions: list[SelfAssessmentAction]
    meta: dict
    origin: CardOrigin


class SelfAssessmentGenerator:
    def generate_card(self, data: SelfAssessmentInput) -> dict:
        state = "completed" if self._has_all_sections(data.rows) else "active"
        card = SelfAssessmentCard(
            state=state,
            payload=self.payload(data.rows, completed=state == "completed"),
            actions=self.actions(state),
            meta={"source": "system", "journey": "journey_1_onboarding", "exam_code": data.exam_code},
            origin=data.origin or OriginAssembler.for_self_assessment(source=data.source),
        )
        return self._validated(card)

    def generate_completed_patch(
        self,
        data: CompletedSelfAssessmentInput,
        *,
        current_card: dict | None = None,
    ) -> dict:
        patch = {
            "state": "completed",
            "payload": self.payload(data.rows, completed=True).model_dump(mode="json"),
            "actions": [],
        }
        if current_card is not None:
            validate_card_patch(current_card, patch)
        return patch

    @classmethod
    def payload(cls, rows: list[SelfAssessmentRowInput], *, completed: bool) -> SelfAssessmentPayload:
        by_section = cls._by_section(rows)
        entries = {
            section: SelfAssessmentEntryPayload(
                level=by_section[section].level,
                notes=by_section[section].notes,
            )
            for section in SECTIONS
            if section in by_section
        }
        submitted_at = None
        self_assessment_id = None
        if completed:
            first = by_section[SECTIONS[0]]
            submitted_at = cls._serialize_submitted_at(first.submitted_at)
            self_assessment_id = first.self_assessment_id
        return SelfAssessmentPayload(
            subjects=list(SECTIONS),
            entries=entries,
            submitted_at=submitted_at,
            self_assessment_id=self_assessment_id,
        )

    @staticmethod
    def actions(state: SelfAssessmentCardState) -> list[SelfAssessmentAction]:
        if state == "completed":
            return []
        return [
            SelfAssessmentAction(
                action_id="submit",
                label="提交自评",
                kind="primary",
                handler="server",
            )
        ]

    @staticmethod
    def _has_all_sections(rows: list[SelfAssessmentRowInput]) -> bool:
        return all(section in {row.section for row in rows} for section in SECTIONS)

    @staticmethod
    def _by_section(rows: list[SelfAssessmentRowInput]) -> dict[str, SelfAssessmentRowInput]:
        return {row.section: row for row in rows}

    @staticmethod
    def _serialize_submitted_at(value: datetime | str | None) -> str:
        if isinstance(value, str):
            return value
        resolved = value or datetime.now(UTC)
        if resolved.tzinfo is None:
            resolved = resolved.replace(tzinfo=UTC)
        return resolved.isoformat()

    @staticmethod
    def _validated(card: SelfAssessmentCard) -> dict:
        data = card.model_dump(mode="json")
        validate_card_part(data)
        return data
