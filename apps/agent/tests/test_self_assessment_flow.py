from __future__ import annotations

from sqlalchemy import select

from app.cards.self_assessment import SELF_ASSESSMENT_EXAM_CODE, SelfAssessmentSubmitPayload
from app.models import LearningActivity, SelfAssessment
from app.services.handlers.self_assessment import handle_self_assessment_submit
from tests.helpers import valid_self_assessment_payload


def test_self_assessment_handler_updates_existing_rows_with_savepoint(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        for section in ("DS", "CO", "OS", "CN"):
            db.add(
                SelfAssessment(
                    user_id=42,
                    exam_code=SELF_ASSESSMENT_EXAM_CODE,
                    section=section,
                    self_level="none",
                    notes=None,
                )
            )
        db.commit()

    payload_data = valid_self_assessment_payload()
    payload_data["entries"]["DS"]["level"] = "advanced"
    payload_data["entries"]["DS"]["notes"] = "重做后熟练"

    with SessionLocal() as db:
        result = handle_self_assessment_submit(
            db,
            user_id=42,
            payload=SelfAssessmentSubmitPayload.model_validate(payload_data),
        )
        db.commit()

    with SessionLocal() as db:
        assessments = db.scalars(select(SelfAssessment).where(SelfAssessment.user_id == 42)).all()
        activities = db.scalars(select(LearningActivity).where(LearningActivity.user_id == 42)).all()

    assert len(assessments) == 4
    assert {row.section: row.self_level for row in assessments}["DS"] == "advanced"
    assert {row.section: row.notes for row in assessments}["DS"] == "重做后熟练"
    assert len(activities) == 1
    assert len(result.response_result["self_assessment_ids"]) == 4
    assert result.completed_payload["entries"]["DS"]["level"] == "advanced"
