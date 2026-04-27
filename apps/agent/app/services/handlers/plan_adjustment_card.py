from __future__ import annotations

from sqlalchemy.orm import Session

from app.cards.plan_adjustment import PLAN_ADJUSTMENT_CARD_TYPE, PlanAdjustmentCandidateActionPayload
from app.core.config import settings
from app.generators.plan_adjustment import PlanAdjustmentGenerator, PlanAdjustmentInput
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult
from app.services.plan.candidates import (
    adopt_plan_candidate,
    build_plan_adjustment_governance_summary,
    dismiss_plan_candidate,
    list_pending_plan_candidates,
)


_GENERATOR = PlanAdjustmentGenerator()


def _center_patch(db: Session, *, user_id: int, current_card: dict) -> dict:
    candidates = list_pending_plan_candidates(db, user_id=user_id)
    governance_summary = build_plan_adjustment_governance_summary(db, user_id=user_id, candidates=candidates)
    return _GENERATOR.generate_patch(
        PlanAdjustmentInput(
            candidates=candidates,
            governance_summary=governance_summary,
            focus_hint=int(governance_summary.get("visible_count") or 0) > 0,
        ),
        current_card=current_card,
    )


class PlanAdjustmentAdoptCandidateHandler(CardActionHandler):
    card_type = PLAN_ADJUSTMENT_CARD_TYPE
    action_id = "adopt_plan_candidate"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "plan_adjustment_card.adopt_plan_candidate":
            raise RuntimeError("forced plan_adjustment_card.adopt_plan_candidate error")

        parsed = PlanAdjustmentCandidateActionPayload.model_validate(payload)
        result = adopt_plan_candidate(db, user_id=context.user_id, candidate_id=parsed.candidate_id)
        follow_up_patches = []
        if result.plan_card_patch:
            follow_up_patches.append(("plan_card", result.plan_card_patch))
        return HandlerResult(
            response_result={
                "candidate_id": parsed.candidate_id,
                "plan_task_id": result.plan_task_id,
                "affected_task_ids": result.affected_task_ids,
                "target_date": result.target_date,
                "duplicate": result.duplicate,
            },
            card_patch=_center_patch(db, user_id=context.user_id, current_card=context.card),
            idempotency_action="plan_adjustment_card.adopt_plan_candidate",
            follow_up_card_type_patches=follow_up_patches,
        )


class PlanAdjustmentDismissCandidateHandler(CardActionHandler):
    card_type = PLAN_ADJUSTMENT_CARD_TYPE
    action_id = "dismiss_plan_candidate"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "plan_adjustment_card.dismiss_plan_candidate":
            raise RuntimeError("forced plan_adjustment_card.dismiss_plan_candidate error")

        parsed = PlanAdjustmentCandidateActionPayload.model_validate(payload)
        dismiss_plan_candidate(db, user_id=context.user_id, candidate_id=parsed.candidate_id)
        return HandlerResult(
            response_result={"candidate_id": parsed.candidate_id, "status": "dismissed"},
            card_patch=_center_patch(db, user_id=context.user_id, current_card=context.card),
            idempotency_action="plan_adjustment_card.dismiss_plan_candidate",
        )
