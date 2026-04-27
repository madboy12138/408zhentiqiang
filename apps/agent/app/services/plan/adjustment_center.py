from __future__ import annotations

from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.cards.plan_adjustment import PLAN_ADJUSTMENT_CARD_TYPE
from app.generators.plan_adjustment import PlanAdjustmentGenerator, PlanAdjustmentInput
from app.models import Thread
from app.services.plan.candidates import build_plan_adjustment_governance_summary, list_pending_plan_candidates
from app.services.thread_events import (
    append_card_update_event,
    emit_assistant_message,
    find_latest_card_by_type,
    patch_message_card,
)


_GENERATOR = PlanAdjustmentGenerator()


def _input(db: Session, *, user_id: int, candidates: list[dict]) -> PlanAdjustmentInput:
    governance_summary = build_plan_adjustment_governance_summary(db, user_id=user_id, candidates=candidates)
    return PlanAdjustmentInput(
        candidates=candidates,
        governance_summary=governance_summary,
        focus_hint=int(governance_summary.get("visible_count") or 0) > 0,
    )


def refresh_plan_adjustment_candidates(db: Session, *, user_id: int) -> None:
    """Evaluate lightweight plan-policy signals and persist pending candidates."""

    from app.services.plan.policy import evaluate_plan_adjustment_signals, execute_policy_result

    result = evaluate_plan_adjustment_signals(db, user_id=user_id)
    execute_policy_result(db, user_id=user_id, result=result)


def sync_plan_adjustment_card_on_home(
    db: Session,
    *,
    user_id: int,
    apply_existing_patch: bool = False,
) -> dict | None:
    """Project pending plan adjustment candidates into the home thread.

    Returning a patch lets card action handlers reuse the existing follow-up
    patch pipeline; direct application is used by home reconnect/init flows.
    """

    home = db.scalar(select(Thread).where(and_(Thread.user_id == user_id, Thread.kind == "home")).with_for_update())
    if home is None:
        return None

    refresh_plan_adjustment_candidates(db, user_id=user_id)
    candidates = list_pending_plan_candidates(db, user_id=user_id)
    existing = find_latest_card_by_type(db, user_id=user_id, card_type=PLAN_ADJUSTMENT_CARD_TYPE)

    if existing is None:
        if not candidates:
            return None
        emit_assistant_message(
            db,
            thread=home,
            content=[_GENERATOR.generate_card(_input(db, user_id=user_id, candidates=candidates))],
        )
        return None

    if existing.card.get("state") == "completed" and candidates:
        emit_assistant_message(
            db,
            thread=home,
            content=[_GENERATOR.generate_card(_input(db, user_id=user_id, candidates=candidates))],
        )
        return None

    if existing.card.get("state") == "completed" and not candidates:
        return None

    patch = _GENERATOR.generate_patch(_input(db, user_id=user_id, candidates=candidates), current_card=existing.card)
    if apply_existing_patch:
        card_id = UUID(str(existing.card["card_id"]))
        patch_message_card(existing.message, card_id=card_id, patch=patch)
        append_card_update_event(db, message=existing.message, card_id=card_id, patch=patch)
        return None
    return patch
