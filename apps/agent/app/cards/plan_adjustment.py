from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


PLAN_ADJUSTMENT_CARD_TYPE = "plan_adjustment_card"
PLAN_ADJUSTMENT_CARD_VERSION = "1.0"


class PlanAdjustmentCandidateActionPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    candidate_id: str = Field(min_length=1, max_length=128)
