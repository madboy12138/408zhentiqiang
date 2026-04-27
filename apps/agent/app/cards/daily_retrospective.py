from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


DAILY_RETROSPECTIVE_CARD_TYPE = "daily_retrospective"
DAILY_RETROSPECTIVE_CARD_VERSION = "1.0"


class DailyRetrospectiveAddReflectionPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    text: str = Field(min_length=1, max_length=2000)


class EmptyDailyRetrospectiveActionPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")


class DailyRetrospectivePlanCandidatePayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    candidate_id: str = Field(min_length=1, max_length=128)
