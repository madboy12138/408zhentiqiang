from __future__ import annotations

from dataclasses import dataclass
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.models import DiagnosticTest, PlanGeneration, SelfAssessment, StudyPlan, UserProfile


@dataclass(frozen=True)
class OnboardingStage:
    name: str
    has_self_assessment: bool
    has_profile: bool
    has_diagnostic_completed: bool
    has_active_plan: bool


def _profile_is_complete(profile: UserProfile | None) -> bool:
    if profile is None:
        return False
    has_minutes = profile.daily_minutes_weekday is not None and profile.daily_minutes_weekend is not None
    has_mode = bool(profile.learning_mode)
    has_primary_subject = profile.learning_mode != "sequential" or bool(profile.primary_subject)
    return has_minutes and has_mode and has_primary_subject and profile.exam_year is not None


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
    has_profile = _profile_is_complete(db.get(UserProfile, user_id))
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
    elif has_self_assessment and has_profile:
        name = "diagnostic"
    else:
        name = "self_assessment"
    return OnboardingStage(
        name=name,
        has_self_assessment=has_self_assessment,
        has_profile=has_profile,
        has_diagnostic_completed=has_diagnostic_completed,
        has_active_plan=has_active_plan,
    )
