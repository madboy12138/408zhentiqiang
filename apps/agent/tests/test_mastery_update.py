from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select

from app.cards.diagnostic_test import DiagnosticSubmitPayload
from app.models import DiagnosticTest, UserKnowledgeState
from app.services.diagnostic_seed import load_seed_questions
from app.services.diagnostic_service import handle_diagnostic_submit


def _payload_for_test(test_id, questions, *, selected: str) -> DiagnosticSubmitPayload:
    return DiagnosticSubmitPayload.model_validate(
        {
            "diagnostic_test_id": str(test_id),
            "answers": [
                {"question_uid": question.question_uid, "selected": selected, "time_spent_ms": 1}
                for _item, question in questions
            ],
        }
    )


def test_mastery_upsert_updates_existing_point_rows_under_sqlite(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        questions = load_seed_questions(db)
        first_test = DiagnosticTest(user_id=42, level="basic", question_count=8)
        db.add(first_test)
        db.flush()
        handle_diagnostic_submit(db, user_id=42, payload=_payload_for_test(first_test.id, questions, selected="A"))
        first_scores = {
            row.point_id: row.mastery_score
            for row in db.scalars(select(UserKnowledgeState).where(UserKnowledgeState.user_id == 42)).all()
        }

        second_test = DiagnosticTest(user_id=42, level="basic", question_count=8)
        db.add(second_test)
        db.flush()
        handle_diagnostic_submit(db, user_id=42, payload=_payload_for_test(second_test.id, questions, selected="D"))
        second_scores = {
            row.point_id: row.mastery_score
            for row in db.scalars(select(UserKnowledgeState).where(UserKnowledgeState.user_id == 42)).all()
        }
        count = db.scalar(select(func.count()).select_from(UserKnowledgeState).where(UserKnowledgeState.user_id == 42))

    assert count == 8
    assert any(second_scores[point_id] != score for point_id, score in first_scores.items())
    assert all(Decimal("0") <= score <= Decimal("1") for score in second_scores.values())
