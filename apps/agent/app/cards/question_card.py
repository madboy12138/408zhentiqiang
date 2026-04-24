from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


QUESTION_CARD_TYPE = "question_card"
QUESTION_CARD_VERSION = "1.0"

QUESTION_CONTEXTS = ("practice", "review", "diagnostic", "diagnostic_inline", "mock_exam")
QUESTION_MODES = ("practice", "review", "diagnostic", "mock_exam", "timed", "mock")


class QuestionCardSubmitPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    selected: Literal["A", "B", "C", "D"]
    time_spent_ms: int = Field(default=0, ge=0)
