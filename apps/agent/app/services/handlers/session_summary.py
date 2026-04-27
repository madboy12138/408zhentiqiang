from __future__ import annotations

from sqlalchemy.orm import Session

from app.cards.session_summary import SESSION_SUMMARY_CARD_TYPE
from app.core.config import settings
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult
from app.services.plan.adjustment_center import sync_plan_adjustment_card_on_home
from app.services.plan.review_suggestions import adopt_review_suggestion


class SessionSummaryAdoptReviewSuggestionHandler(CardActionHandler):
    card_type = SESSION_SUMMARY_CARD_TYPE
    action_id = "adopt_review_suggestion"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "session_summary.adopt_review_suggestion":
            raise RuntimeError("forced session_summary.adopt_review_suggestion error")

        del payload
        result = adopt_review_suggestion(db, user_id=context.user_id, card=context.card)
        follow_up_patches = []
        if result.get("plan_card_patch"):
            follow_up_patches.append(("plan_card", result["plan_card_patch"]))
        adjustment_patch = sync_plan_adjustment_card_on_home(db, user_id=context.user_id)
        if adjustment_patch:
            follow_up_patches.append(("plan_adjustment_card", adjustment_patch))
        return HandlerResult(
            response_result={
                "plan_task_id": result["plan_task_id"],
                "target_date": result["target_date"],
                "duplicate": bool(result.get("duplicate")),
            },
            card_patch=result["card_patch"],
            idempotency_action="session_summary.adopt_review_suggestion",
            follow_up_card_type_patches=follow_up_patches,
        )
