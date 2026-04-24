from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


SECTIONS = ("DS", "CO", "OS", "CN")
LEVELS = ("none", "basic", "intermediate", "advanced")
SELF_ASSESSMENT_EXAM_CODE = "408"
SELF_ASSESSMENT_CARD_TYPE = "self_assessment"
SELF_ASSESSMENT_CARD_VERSION = "1.0"

SectionCode = Literal["DS", "CO", "OS", "CN"]
SelfAssessmentLevel = Literal["none", "basic", "intermediate", "advanced"]


class SelfAssessmentEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    level: SelfAssessmentLevel
    notes: str | None = Field(default=None, max_length=500)


class SelfAssessmentSubmitPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    entries: dict[SectionCode, SelfAssessmentEntry]

    @model_validator(mode="after")
    def require_all_sections(self) -> "SelfAssessmentSubmitPayload":
        provided_sections = set(self.entries)
        expected_sections = set(SECTIONS)
        if provided_sections != expected_sections:
            missing = sorted(expected_sections - provided_sections)
            extra = sorted(provided_sections - expected_sections)
            details = []
            if missing:
                details.append(f"missing: {','.join(missing)}")
            if extra:
                details.append(f"extra: {','.join(extra)}")
            raise ValueError("; ".join(details) or "entries must contain DS, CO, OS, CN")
        return self
