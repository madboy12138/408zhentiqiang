from __future__ import annotations

from pydantic import BaseModel, ConfigDict


PLAN_CARD_TYPE = "plan_card"
PLAN_CARD_VERSION = "1.0"


class EmptyPlanActionPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")
