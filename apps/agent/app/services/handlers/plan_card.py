from __future__ import annotations

from fastapi import HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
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
from app.services.plan import apply_rollover_decision, adopt_plan, regenerate_plan, set_plan_task_status, submit_plan_generation
from app.services.plan.dialog_hooks import build_plan_dialog_hook_content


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
            card_patch={
                "state": "completed",
                "actions": _PLAN_GENERATOR.management_actions(),
                "payload": {"adopted_at": result.get("adopted_at")},
            },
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
                    rationale="正在重新生成本周计划",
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


class PlanTaskStatusPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    task_id: str = Field(min_length=1)
    status: str = Field(min_length=1)


class PlanRolloverDecisionPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    decision: str = Field(min_length=1)
    task_ids: list[str] = Field(default_factory=list)


class PlanCardTaskStatusHandler(CardActionHandler):
    card_type = PLAN_CARD_TYPE
    action_id = "set_task_status"
    allowed_states = {"active", "completed"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        parsed = PlanTaskStatusPayload.model_validate(payload)
        patch = set_plan_task_status(
            db,
            user_id=context.user_id,
            plan_task_id=parsed.task_id,
            task_status=parsed.status,
        )
        return HandlerResult(
            response_result={"task_id": parsed.task_id, "status": parsed.status},
            card_patch=patch,
            idempotency_action="plan_card.set_task_status",
        )


class PlanCardRolloverDecisionHandler(CardActionHandler):
    card_type = PLAN_CARD_TYPE
    action_id = "rollover_decision"
    allowed_states = {"active", "completed"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        parsed = PlanRolloverDecisionPayload.model_validate(payload)
        task_ids = parsed.task_ids
        if not task_ids:
            card_payload = context.card.get("payload") if isinstance(context.card.get("payload"), dict) else {}
            rollover = card_payload.get("rollover") if isinstance(card_payload.get("rollover"), dict) else {}
            raw_task_ids = rollover.get("task_ids") if isinstance(rollover.get("task_ids"), list) else []
            task_ids = [str(item) for item in raw_task_ids if str(item or "").strip()]
        patch = apply_rollover_decision(
            db,
            user_id=context.user_id,
            task_ids=task_ids,
            decision=parsed.decision,
        )
        follow_up_messages: list[list[dict]] = []
        if parsed.decision == "skip":
            hook_content = build_plan_dialog_hook_content(
                db,
                user_id=context.user_id,
                scenario="skipped_current_week_transition",
                trigger="rollover_skip_selected",
                context={"rollover_decision": {"decision": parsed.decision, "task_ids": task_ids}},
            )
            if hook_content is not None:
                follow_up_messages.append(hook_content)
        return HandlerResult(
            response_result={"decision": parsed.decision, "task_ids": task_ids},
            card_patch=patch,
            idempotency_action="plan_card.rollover_decision",
            follow_up_messages=follow_up_messages,
        )
