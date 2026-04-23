from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE, SelfAssessmentEntry, SelfAssessmentSubmitPayload
from app.core.config import settings
from app.models import LearningActivity, SelfAssessment
from app.services.diagnostic_service import build_diagnostic_card
from app.services.handlers.base import CardActionContext, CardActionHandler, HandlerResult


@dataclass(frozen=True)
class SelfAssessmentSubmitResult:
    response_result: dict
    completed_payload: dict


def _normalize_notes(notes: str | None) -> str | None:
    if notes is None:
        return None
    normalized = notes.strip()
    return normalized or None


def _serialize_submitted_at(value: datetime | None, fallback: datetime) -> str:
    resolved = value or fallback
    if resolved.tzinfo is None:
        resolved = resolved.replace(tzinfo=UTC)
    return resolved.isoformat()


def _serialize_completed_payload(
    assessments: list[SelfAssessment],
    *,
    submitted_at: datetime,
) -> dict:
    by_section = {row.section: row for row in assessments}
    entries = {
        section: {
            "level": by_section[section].self_level,
            "notes": by_section[section].notes,
        }
        for section in SECTIONS
    }
    first_assessment = by_section[SECTIONS[0]]
    return {
        "subjects": list(SECTIONS),
        "entries": entries,
        "submitted_at": _serialize_submitted_at(first_assessment.submitted_at, submitted_at),
        "self_assessment_id": str(first_assessment.id),
    }


def _select_existing_assessment(
    db: Session,
    *,
    user_id: int,
    section: str,
) -> SelfAssessment | None:
    return db.scalar(
        select(SelfAssessment)
        .where(
            and_(
                SelfAssessment.user_id == user_id,
                SelfAssessment.exam_code == SELF_ASSESSMENT_EXAM_CODE,
                SelfAssessment.section == section,
            )
        )
        .with_for_update()
    )


def _upsert_self_assessment(
    db: Session,
    *,
    user_id: int,
    section: str,
    entry: SelfAssessmentEntry,
    submitted_at: datetime,
) -> SelfAssessment:
    notes = _normalize_notes(entry.notes)
    assessment = SelfAssessment(
        user_id=user_id,
        exam_code=SELF_ASSESSMENT_EXAM_CODE,
        section=section,
        self_level=entry.level,
        notes=notes,
        submitted_at=submitted_at,
    )

    try:
        with db.begin_nested():
            db.add(assessment)
            db.flush()
        return assessment
    except IntegrityError:
        existing = _select_existing_assessment(db, user_id=user_id, section=section)
        if existing is None:
            raise
        existing.self_level = entry.level
        existing.notes = notes
        existing.submitted_at = submitted_at
        db.flush()
        return existing


def apply_partial_self_assessment(db: Session, *, user_id: int, deltas: list) -> list[SelfAssessment]:
    submitted_at = datetime.now(UTC)
    assessments: list[SelfAssessment] = []
    for delta in deltas:
        if isinstance(delta, dict):
            section = delta.get("section")
            level = delta.get("level")
            notes = delta.get("notes")
        else:
            section = getattr(delta, "section", None)
            level = getattr(delta, "level", None)
            notes = getattr(delta, "notes", None)
        if section not in SECTIONS:
            continue
        entry = SelfAssessmentEntry.model_validate({"level": level, "notes": notes})
        assessments.append(
            _upsert_self_assessment(
                db,
                user_id=user_id,
                section=section,
                entry=entry,
                submitted_at=submitted_at,
            )
        )
    return assessments


def handle_self_assessment_submit(
    db: Session,
    *,
    user_id: int,
    payload: SelfAssessmentSubmitPayload,
) -> SelfAssessmentSubmitResult:
    submitted_at = datetime.now(UTC)
    assessments: list[SelfAssessment] = []

    for section in SECTIONS:
        entry = payload.entries[section]
        assessments.append(
            _upsert_self_assessment(
                db,
                user_id=user_id,
                section=section,
                entry=entry,
                submitted_at=submitted_at,
            )
        )

    first_assessment = assessments[0]
    activity = LearningActivity(
        user_id=user_id,
        type="self_assessment",
        ref_type="self_assessment",
        ref_id=str(first_assessment.id),
        duration_ms=0,
        alignment="aligned",
        occurred_at=submitted_at,
    )
    db.add(activity)
    db.flush()

    return SelfAssessmentSubmitResult(
        response_result={
            "self_assessment_ids": [str(row.id) for row in assessments],
            "learning_activity_id": str(activity.id),
        },
        completed_payload=_serialize_completed_payload(assessments, submitted_at=submitted_at),
    )


class SelfAssessmentSubmitHandler(CardActionHandler):
    card_type = "self_assessment"
    action_id = "submit"
    allowed_states = {"active"}

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        if settings.agent_force_action_error == "self_assessment.submit":
            raise RuntimeError("forced self_assessment.submit error")

        parsed = SelfAssessmentSubmitPayload.model_validate(payload)
        result = handle_self_assessment_submit(db, user_id=context.user_id, payload=parsed)
        diagnostic_card = build_diagnostic_card(db, user_id=context.user_id)
        return HandlerResult(
            response_result=result.response_result,
            card_patch={
                "state": "completed",
                "payload": result.completed_payload,
                "actions": [],
            },
            idempotency_action="self_assessment.submit",
            follow_up_messages=[[diagnostic_card]],
        )
