from __future__ import annotations

from pydantic import BaseModel, ConfigDict


PLAN_CARD_TYPE = "plan_card"
PLAN_CARD_VERSION = "1.0"

PLAN_CARD_MODES = ("long_term", "weekly", "mid_term", "today")
PLAN_CARD_DEFAULT_MODE = "weekly"

PLAN_CARD_SCOPES = ("user", "goal", "subject")
PLAN_CARD_DEFAULT_SCOPE = "goal"

PLAN_CARD_CONFIDENCE_LEVELS = ("high", "medium", "low")
PLAN_CARD_DEFAULT_CONFIDENCE = "high"
PLAN_CARD_VARIANTS = ("default", "with_rollover")


class EmptyPlanActionPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")
