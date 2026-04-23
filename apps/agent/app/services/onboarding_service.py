from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.cards.onboarding_welcome import (
    ONBOARDING_WELCOME_CARD_TYPE,
    ONBOARDING_WELCOME_CARD_VERSION,
    build_onboarding_progress_payload,
)
from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.models import DiagnosticTest, PlanGeneration, SelfAssessment, StudyPlan


@dataclass(frozen=True)
class OnboardingStage:
    name: str
    has_self_assessment: bool
    has_diagnostic_completed: bool
    has_active_plan: bool


def derive_onboarding_stage(db: Session, *, user_id: int) -> OnboardingStage:
    self_sections = set(
        db.scalars(
            select(SelfAssessment.section).where(
                and_(
                    SelfAssessment.user_id == user_id,
                    SelfAssessment.exam_code == SELF_ASSESSMENT_EXAM_CODE,
                )
            )
        ).all()
    )
    has_self_assessment = all(section in self_sections for section in SECTIONS)
    has_diagnostic_completed = (
        db.scalar(
            select(DiagnosticTest.id)
            .where(and_(DiagnosticTest.user_id == user_id, DiagnosticTest.completed_at.is_not(None)))
            .limit(1)
        )
        is not None
    )
    has_active_plan = (
        db.scalar(select(StudyPlan.id).where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True))).limit(1))
        is not None
    )
    has_plan_generation = (
        db.scalar(select(PlanGeneration.id).where(PlanGeneration.user_id == user_id).limit(1)) is not None
    )

    if has_active_plan:
        name = "completed"
    elif has_plan_generation or has_diagnostic_completed:
        name = "plan"
    elif has_self_assessment:
        name = "diagnostic"
    else:
        name = "self_assessment"
    return OnboardingStage(
        name=name,
        has_self_assessment=has_self_assessment,
        has_diagnostic_completed=has_diagnostic_completed,
        has_active_plan=has_active_plan,
    )


def build_onboarding_welcome_card(stage: str) -> dict:
    return {
        "type": "card",
        "card_id": str(uuid4()),
        "card_type": ONBOARDING_WELCOME_CARD_TYPE,
        "card_version": ONBOARDING_WELCOME_CARD_VERSION,
        "state": "archived" if stage == "completed" else "active",
        "payload": build_onboarding_progress_payload(stage),
        "actions": [],
        "meta": {"source": "system", "journey": "journey_1_onboarding", "exam_code": "408"},
    }
