from __future__ import annotations

from sqlalchemy.orm import Session

from app.cards.home_ask_agent_card import HOME_ASK_AGENT_CARD_TYPE
from app.core.config import settings
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult
from app.services.inline.thread_io import create_or_get_inline_thread


class HomeAskAgentCardAskAgentHandler(CardActionHandler):
    card_type = HOME_ASK_AGENT_CARD_TYPE
    action_id = "ask_agent"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "home_ask_agent_card.ask_agent":
            raise RuntimeError("forced home_ask_agent_card.ask_agent error")

        thread = create_or_get_inline_thread(
            db,
            user_id=context.user_id,
            parent_thread_id=context.thread_id,
            card_id=context.card_id,
            card=context.card,
            source="home",
        )
        return HandlerResult(
            response_result={"thread_id": str(thread.id), "origin": "home"},
            card_patch=None,
            idempotency_action="home_ask_agent_card.ask_agent",
        )
