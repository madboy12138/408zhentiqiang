from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.cards.plan_card import (
    PLAN_CARD_DEFAULT_CONFIDENCE,
    PLAN_CARD_DEFAULT_MODE,
    PLAN_CARD_DEFAULT_SCOPE,
    PLAN_CARD_TYPE,
    EmptyPlanActionPayload,
)
from app.core.config import settings
from app.generators.plan import PendingPlanInput, PlanGenerator
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult
from app.services.plan_service import adopt_plan, regenerate_plan, submit_plan_generation


_PLAN_GENERATOR = PlanGenerator()


def _card_payload_value(card: dict, key: str) -> str:
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    value = str(payload.get(key) or "").strip()
    if not value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "card_payload_invalid", "message": f"卡片缺少 {key}"},
        )
    return value


class PlanCardAdoptHandler(CardActionHandler):
    card_type = PLAN_CARD_TYPE
    action_id = "adopt"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "plan_card.adopt":
            raise RuntimeError("forced plan_card.adopt error")

        EmptyPlanActionPayload.model_validate(payload)
        plan_id = _card_payload_value(context.card, "plan_id")
        result = adopt_plan(db, user_id=context.user_id, plan_id=plan_id)
        return HandlerResult(
            response_result=result,
            card_patch={"state": "completed", "actions": [], "payload": {"adopted_at": result.get("adopted_at")}},
            idempotency_action="plan_card.adopt",
        )


class PlanCardRegenerateHandler(CardActionHandler):
    card_type = PLAN_CARD_TYPE
    action_id = "regenerate"
    allowed_states = {"active", "pending"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "plan_card.regenerate":
            raise RuntimeError("forced plan_card.regenerate error")

        EmptyPlanActionPayload.model_validate(payload)
        diagnostic_test_id = _card_payload_value(context.card, "diagnostic_test_id")
        generation = regenerate_plan(db, user_id=context.user_id, diagnostic_test_id=diagnostic_test_id)
        generation_id = str(generation.id)
        current_payload = context.card.get("payload") if isinstance(context.card.get("payload"), dict) else {}
        return HandlerResult(
            response_result={"generation_id": generation_id},
            card_patch=_PLAN_GENERATOR.generate_pending_patch(
                PendingPlanInput(
                    generation_id=generation_id,
                    diagnostic_test_id=diagnostic_test_id,
                    mode=current_payload.get("mode") or PLAN_CARD_DEFAULT_MODE,
                    scope=current_payload.get("scope") or PLAN_CARD_DEFAULT_SCOPE,
                    confidence_level=current_payload.get("confidence_level") or PLAN_CARD_DEFAULT_CONFIDENCE,
                    rationale="正在重新生成 14 天计划",
                ),
                clear_plan_fields=True,
            ),
            idempotency_action="plan_card.regenerate",
            post_commit=lambda: submit_plan_generation(
                user_id=context.user_id,
                card_id=context.card_id,
                generation_id=generation_id,
                diagnostic_test_id=diagnostic_test_id,
            ),
        )
