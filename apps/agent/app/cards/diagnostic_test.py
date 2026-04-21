from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


DIAGNOSTIC_TEST_CARD_TYPE = "diagnostic_test"
DIAGNOSTIC_TEST_CARD_VERSION = "1.0"


class DiagnosticAnswerPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question_uid: str = Field(min_length=1, max_length=64)
    selected: str = Field(min_length=1, max_length=4)
    time_spent_ms: int = Field(default=0, ge=0)


class DiagnosticSubmitPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    diagnostic_test_id: UUID
    phase: Literal["basic"] = "basic"
    answers: list[DiagnosticAnswerPayload]

    @model_validator(mode="after")
    def require_eight_answers(self) -> "DiagnosticSubmitPayload":
        if len(self.answers) != 8:
            raise ValueError("answers must contain exactly 8 items")
        return self
