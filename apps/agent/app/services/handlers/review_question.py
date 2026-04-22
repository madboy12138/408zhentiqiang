from __future__ import annotations

from sqlalchemy.orm import Session

from app.cards.review_question import REVIEW_QUESTION_CARD_TYPE, ReviewQuestionSubmitPayload
from app.core.config import settings
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult
from app.services.review_service import handle_review_question_submit


class ReviewQuestionSubmitHandler(CardActionHandler):
    card_type = REVIEW_QUESTION_CARD_TYPE
    action_id = "submit"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "review_question.submit":
            raise RuntimeError("forced review_question.submit error")

        parsed = ReviewQuestionSubmitPayload.model_validate(payload)
        result = handle_review_question_submit(
            db,
            user_id=context.user_id,
            card_id=context.card_id,
            card=context.card,
            payload=parsed,
        )
        return HandlerResult(
            response_result=result.response_result,
            card_patch=result.card_patch,
            idempotency_action="review_question.submit",
            follow_up_messages=result.follow_up_messages,
            follow_up_card_type_patches=result.follow_up_card_type_patches,
        )
