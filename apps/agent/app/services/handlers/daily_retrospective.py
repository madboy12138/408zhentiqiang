from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.cards.daily_retrospective import (
    DAILY_RETROSPECTIVE_CARD_TYPE,
    DailyRetrospectiveAddReflectionPayload,
    DailyRetrospectivePlanCandidatePayload,
    EmptyDailyRetrospectiveActionPayload,
)
from app.core.config import settings
from app.generators.retrospective import RetrospectiveGenerator
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult
from app.services.plan.adjustment_center import sync_plan_adjustment_card_on_home
from app.services.plan.candidates import (
    adopt_plan_candidate,
    build_plan_adjustment_governance_summary,
    dismiss_plan_candidate,
    list_pending_plan_candidates,
)
from app.services.retrospective_service import (
    regenerate_next_day_plan,
    skip_next_plan,
    update_retrospective_reflection,
)


_RETROSPECTIVE_GENERATOR = RetrospectiveGenerator()


def _retrospective_id(card: dict) -> str:
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    value = str(payload.get("retrospective_id") or "").strip()
    if not value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "card_payload_invalid", "message": "卡片缺少 retrospective_id"},
        )
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "card_payload_invalid", "message": "retrospective_id 无效"},
        ) from exc


class DailyRetrospectiveAddReflectionHandler(CardActionHandler):
    card_type = DAILY_RETROSPECTIVE_CARD_TYPE
    action_id = "add_reflection"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "daily_retrospective.add_reflection":
            raise RuntimeError("forced daily_retrospective.add_reflection error")

        parsed = DailyRetrospectiveAddReflectionPayload.model_validate(
            {"text": str((payload or {}).get("text") or "").strip()}
        )
        result = update_retrospective_reflection(
            db,
            user_id=context.user_id,
            retrospective_id=_retrospective_id(context.card),
            text=parsed.text,
        )
        return HandlerResult(
            response_result=result,
            card_patch=_RETROSPECTIVE_GENERATOR.generate_reflection_patch(
                result["user_reflection_text"],
                current_card=context.card,
            ),
            idempotency_action="daily_retrospective.add_reflection",
        )


class DailyRetrospectiveSkipNextPlanHandler(CardActionHandler):
    card_type = DAILY_RETROSPECTIVE_CARD_TYPE
    action_id = "skip_next_plan"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "daily_retrospective.skip_next_plan":
            raise RuntimeError("forced daily_retrospective.skip_next_plan error")

        EmptyDailyRetrospectiveActionPayload.model_validate(payload)
        result = skip_next_plan(db, user_id=context.user_id, retrospective_id=_retrospective_id(context.card))
        return HandlerResult(
            response_result=result,
            card_patch=_RETROSPECTIVE_GENERATOR.generate_completed_patch(current_card=context.card),
            idempotency_action="daily_retrospective.skip_next_plan",
        )


class DailyRetrospectiveGenerateNextDayPlanHandler(CardActionHandler):
    card_type = DAILY_RETROSPECTIVE_CARD_TYPE
    action_id = "generate_next_day_plan"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "daily_retrospective.generate_next_day_plan":
            raise RuntimeError("forced daily_retrospective.generate_next_day_plan error")

        EmptyDailyRetrospectiveActionPayload.model_validate(payload)
        result = regenerate_next_day_plan(
            db,
            user_id=context.user_id,
            retrospective_id=_retrospective_id(context.card),
        )
        follow_up_patches = []
        if result.get("plan_card_patch"):
            follow_up_patches.append(("plan_card", result["plan_card_patch"]))
        return HandlerResult(
            response_result={
                "next_plan_tasks_added": int(result["next_plan_tasks_added"] or 0),
                "rolled_count": int(result["rolled_count"] or 0),
                "target_date": result.get("target_date"),
            },
            card_patch=_RETROSPECTIVE_GENERATOR.generate_next_plan_completed_patch(
                tasks_added=int(result["next_plan_tasks_added"] or 0),
                rolled_count=int(result["rolled_count"] or 0),
                current_card=context.card,
            ),
            idempotency_action="daily_retrospective.generate_next_day_plan",
            follow_up_card_type_patches=follow_up_patches,
        )


class DailyRetrospectiveAdoptPlanCandidateHandler(CardActionHandler):
    card_type = DAILY_RETROSPECTIVE_CARD_TYPE
    action_id = "adopt_plan_candidate"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "daily_retrospective.adopt_plan_candidate":
            raise RuntimeError("forced daily_retrospective.adopt_plan_candidate error")

        parsed = DailyRetrospectivePlanCandidatePayload.model_validate(payload)
        result = adopt_plan_candidate(db, user_id=context.user_id, candidate_id=parsed.candidate_id)
        follow_up_patches = []
        if result.plan_card_patch:
            follow_up_patches.append(("plan_card", result.plan_card_patch))
        adjustment_patch = sync_plan_adjustment_card_on_home(db, user_id=context.user_id)
        candidates = list_pending_plan_candidates(db, user_id=context.user_id)
        governance = build_plan_adjustment_governance_summary(db, user_id=context.user_id, candidates=candidates)
        if adjustment_patch:
            follow_up_patches.append(("plan_adjustment_card", adjustment_patch))
        return HandlerResult(
            response_result={
                "candidate_id": parsed.candidate_id,
                "plan_task_id": result.plan_task_id,
                "affected_task_ids": result.affected_task_ids,
                "target_date": result.target_date,
                "duplicate": result.duplicate,
            },
            card_patch=_RETROSPECTIVE_GENERATOR.generate_plan_candidates_patch(
                plan_adjustment_candidates=candidates,
                plan_adjustment_governance=governance,
                current_card=context.card,
            ),
            idempotency_action="daily_retrospective.adopt_plan_candidate",
            follow_up_card_type_patches=follow_up_patches,
        )


class DailyRetrospectiveDismissPlanCandidateHandler(CardActionHandler):
    card_type = DAILY_RETROSPECTIVE_CARD_TYPE
    action_id = "dismiss_plan_candidate"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "daily_retrospective.dismiss_plan_candidate":
            raise RuntimeError("forced daily_retrospective.dismiss_plan_candidate error")

        parsed = DailyRetrospectivePlanCandidatePayload.model_validate(payload)
        dismiss_plan_candidate(db, user_id=context.user_id, candidate_id=parsed.candidate_id)
        follow_up_patches = []
        adjustment_patch = sync_plan_adjustment_card_on_home(db, user_id=context.user_id)
        candidates = list_pending_plan_candidates(db, user_id=context.user_id)
        governance = build_plan_adjustment_governance_summary(db, user_id=context.user_id, candidates=candidates)
        if adjustment_patch:
            follow_up_patches.append(("plan_adjustment_card", adjustment_patch))
        return HandlerResult(
            response_result={"candidate_id": parsed.candidate_id, "status": "dismissed"},
            card_patch=_RETROSPECTIVE_GENERATOR.generate_plan_candidates_patch(
                plan_adjustment_candidates=candidates,
                plan_adjustment_governance=governance,
                current_card=context.card,
            ),
            idempotency_action="daily_retrospective.dismiss_plan_candidate",
            follow_up_card_type_patches=follow_up_patches,
        )
