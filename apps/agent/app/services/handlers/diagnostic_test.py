from __future__ import annotations

from sqlalchemy.orm import Session

from app.cards.diagnostic_test import DIAGNOSTIC_TEST_CARD_TYPE, DiagnosticSubmitPayload
from app.core.config import settings
from app.generators.question import DiagnosticCardInput, QuestionGenerator
from app.services.diagnostic_service import handle_diagnostic_submit
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult
from app.services.plan_service import create_pending_plan_card, submit_plan_generation


class DiagnosticTestSubmitHandler(CardActionHandler):
    card_type = DIAGNOSTIC_TEST_CARD_TYPE
    action_id = "submit"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "diagnostic_test.submit":
            raise RuntimeError("forced diagnostic_test.submit error")

        parsed = DiagnosticSubmitPayload.model_validate(payload)
        result = handle_diagnostic_submit(db, user_id=context.user_id, payload=parsed)
        plan_card = create_pending_plan_card(
            db,
            user_id=context.user_id,
            diagnostic_test_id=result.diagnostic_test_id,
        )
        generation_id = str(plan_card["payload"]["generation_id"])
        card_id = str(plan_card["card_id"])
        diagnostic_test_id = result.diagnostic_test_id

        return HandlerResult(
            response_result=result.response_result,
            card_patch=QuestionGenerator().generate_diagnostic_completed_patch(
                DiagnosticCardInput.model_validate(result.completed_payload),
                current_card=context.card,
            ),
            idempotency_action="diagnostic_test.submit",
            follow_up_messages=[[plan_card]],
            post_commit=lambda: submit_plan_generation(
                user_id=context.user_id,
                card_id=card_id,
                generation_id=generation_id,
                diagnostic_test_id=diagnostic_test_id,
            ),
        )
