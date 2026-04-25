from __future__ import annotations

from sqlalchemy.orm import Session

from app.cards.question_card import QUESTION_CARD_TYPE, QuestionCardSubmitPayload
from app.core.config import settings
from app.orchestrator.deferred_queue import release_immersion_and_drain_deferred
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult
from app.services.inline.thread_io import create_or_get_inline_thread
from app.services.plan.dialog_hooks import build_plan_dialog_hook_content
from app.services.practice_service import handle_practice_question_submit
from app.services.review_service import handle_review_question_submit


def _resolve_context(card: dict) -> str:
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    return str(payload.get("context") or "practice")


class QuestionCardSubmitHandler(CardActionHandler):
    card_type = QUESTION_CARD_TYPE
    action_id = "submit"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        card_context = _resolve_context(context.card)
        is_review = card_context == "review"
        force_key = "review_question.submit" if is_review else "practice_question.submit"
        if settings.agent_force_action_error == force_key:
            raise RuntimeError(f"forced {force_key} error")

        parsed = QuestionCardSubmitPayload.model_validate(payload)
        submit_fn = handle_review_question_submit if is_review else handle_practice_question_submit
        result = submit_fn(
            db,
            user_id=context.user_id,
            card_id=context.card_id,
            card=context.card,
            payload=parsed,
        )
        follow_up_messages = list(result.follow_up_messages)
        if not is_review and result.dialog_hook_context is not None:
            hook_content = build_plan_dialog_hook_content(
                db,
                user_id=context.user_id,
                scenario="low_practice_score",
                trigger="learning_activity_created",
                context=result.dialog_hook_context,
            )
            if hook_content is not None:
                follow_up_messages.append(hook_content)
        return HandlerResult(
            response_result=result.response_result,
            card_patch=result.card_patch,
            idempotency_action=force_key,
            follow_up_messages=follow_up_messages,
            follow_up_card_type_patches=result.follow_up_card_type_patches,
            post_commit=lambda: release_immersion_and_drain_deferred(context.user_id),
        )


class QuestionCardAskAgentHandler(CardActionHandler):
    card_type = QUESTION_CARD_TYPE
    action_id = "ask_agent"
    allowed_states = {"submitted"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        card_context = _resolve_context(context.card)
        source = "review" if card_context == "review" else "practice"
        force_key = f"{source}_question.ask_agent"
        if settings.agent_force_action_error == force_key:
            raise RuntimeError(f"forced {force_key} error")

        thread = create_or_get_inline_thread(
            db,
            user_id=context.user_id,
            parent_thread_id=context.thread_id,
            card_id=context.card_id,
            card=context.card,
            source=source,
        )
        return HandlerResult(
            response_result={"thread_id": str(thread.id)},
            card_patch=None,
            idempotency_action=force_key,
        )
