from __future__ import annotations

from sqlalchemy.orm import Session

from app.cards.practice_question import PRACTICE_QUESTION_CARD_TYPE, PracticeQuestionSubmitPayload
from app.core.config import settings
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult
from app.services.practice_service import handle_practice_question_submit


class PracticeQuestionSubmitHandler(CardActionHandler):
    card_type = PRACTICE_QUESTION_CARD_TYPE
    action_id = "submit"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "practice_question.submit":
            raise RuntimeError("forced practice_question.submit error")

        parsed = PracticeQuestionSubmitPayload.model_validate(payload)
        result = handle_practice_question_submit(
            db,
            user_id=context.user_id,
            card_id=context.card_id,
            card=context.card,
            payload=parsed,
        )
        return HandlerResult(
            response_result=result.response_result,
            card_patch=result.card_patch,
            idempotency_action="practice_question.submit",
            follow_up_messages=result.follow_up_messages,
            follow_up_card_type_patches=result.follow_up_card_type_patches,
        )
