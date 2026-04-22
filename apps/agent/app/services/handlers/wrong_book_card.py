from __future__ import annotations

from sqlalchemy.orm import Session

from app.cards.wrong_book_card import WRONG_BOOK_CARD_TYPE
from app.core.config import settings
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult
from app.services.review_service import start_review_from_home_card


class WrongBookCardStartReviewHandler(CardActionHandler):
    card_type = WRONG_BOOK_CARD_TYPE
    action_id = "start_review"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "wrong_book_card.start_review":
            raise RuntimeError("forced wrong_book_card.start_review error")

        thread, session = start_review_from_home_card(db, user_id=context.user_id)
        return HandlerResult(
            response_result={"thread_id": str(thread.id), "review_session_id": str(session.id)},
            card_patch={"payload": {"last_started_review_thread_id": str(thread.id)}},
            idempotency_action="wrong_book_card.start_review",
        )
