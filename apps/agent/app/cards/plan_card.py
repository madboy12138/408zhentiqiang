from __future__ import annotations

from pydantic import BaseModel, ConfigDict


PLAN_CARD_TYPE = "plan_card"
PLAN_CARD_VERSION = "1.0"

PLAN_CARD_SCOPES = ("user", "goal", "subject")
PLAN_CARD_DEFAULT_SCOPE = "goal"


class EmptyPlanActionPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")
