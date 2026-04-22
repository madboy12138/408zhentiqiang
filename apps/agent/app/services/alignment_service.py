from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import PlanTask, StudyPlan
from app.services.syllabus_service import subject_of


Alignment = Literal["aligned", "ad_hoc_nearby", "ad_hoc_far"]


def _today():
    return datetime.now(UTC).date()


def compute_alignment(db: Session, *, user_id: int, point_ids: list[str]) -> Alignment:
    candidate_ids = {str(point_id).strip() for point_id in point_ids if str(point_id or "").strip()}
    if not candidate_ids:
        return "ad_hoc_far"

    rows = db.scalars(
        select(PlanTask.point_ids)
        .join(StudyPlan, StudyPlan.id == PlanTask.plan_id)
        .where(
            and_(
                StudyPlan.user_id == user_id,
                StudyPlan.is_active.is_(True),
                PlanTask.user_id == user_id,
                PlanTask.date == _today(),
            )
        )
    ).all()
    plan_point_ids = {str(point_id) for row in rows for point_id in (row or []) if str(point_id or "").strip()}
    if plan_point_ids & candidate_ids:
        return "aligned"

    today_subjects = {subject_of(point_id) for point_id in plan_point_ids}
    candidate_subjects = {subject_of(point_id) for point_id in candidate_ids}
    today_subjects.discard(None)
    candidate_subjects.discard(None)
    if today_subjects & candidate_subjects:
        return "ad_hoc_nearby"
    return "ad_hoc_far"
