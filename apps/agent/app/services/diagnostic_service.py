from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.cards.diagnostic_test import DIAGNOSTIC_TEST_CARD_TYPE, DIAGNOSTIC_TEST_CARD_VERSION, DiagnosticSubmitPayload
from app.models import DiagnosticAnswer, DiagnosticTest, Question, UserKnowledgeState
from app.services.diagnostic_seed import load_seed_questions


def _error(status_code: int, code: str, message: str, *, field: str | None = None) -> HTTPException:
    detail = {"code": code, "message": message}
    if field:
        detail["field"] = field
    return HTTPException(status_code=status_code, detail=detail)


def _now() -> datetime:
    return datetime.now(UTC)


def _question_payload(sequence_number: int, question: Question, *, difficulty: str) -> dict:
    return {
        "sequence_number": sequence_number,
        "question_uid": question.question_uid,
        "section": str(question.section or "").upper(),
        "difficulty": difficulty,
        "title": question.title,
        "stem": question.stem,
        "options": question.options or [],
        "point_ids": question.point_ids or [],
    }


def build_diagnostic_card(db: Session, *, user_id: int) -> dict:
    test = DiagnosticTest(user_id=user_id, level="basic", question_count=8)
    db.add(test)
    db.flush()

    questions = [
        _question_payload(item.sequence_number, question, difficulty=item.difficulty)
        for item, question in load_seed_questions(db)
    ]
    return {
        "type": "card",
        "card_id": str(uuid4()),
        "card_type": DIAGNOSTIC_TEST_CARD_TYPE,
        "card_version": DIAGNOSTIC_TEST_CARD_VERSION,
        "state": "active",
        "payload": {
            "phase": "basic",
            "diagnostic_test_id": str(test.id),
            "questions": questions,
            "answers": {},
        },
        "actions": [{"action_id": "submit", "label": "提交诊断", "kind": "primary", "handler": "server"}],
        "meta": {"source": "system", "journey": "journey_1_onboarding", "exam_code": "408"},
    }


def _normalize_selected(value: str) -> str:
    return str(value or "").strip().upper()


def _mastery_value(correct_count: int, total_count: int) -> Decimal:
    if total_count <= 0:
        return Decimal("0.500")
    ratio = Decimal(correct_count) / Decimal(total_count)
    return Decimal("0.250") + (ratio * Decimal("0.500"))


def _upsert_mastery(
    db: Session,
    *,
    user_id: int,
    point_id: str,
    mastery_score: Decimal,
    confidence: Decimal,
    now: datetime,
) -> None:
    row = UserKnowledgeState(
        user_id=user_id,
        point_id=point_id,
        mastery_score=mastery_score,
        confidence=confidence,
        last_activity_at=now,
        updated_at=now,
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError:
        existing = db.scalar(
            select(UserKnowledgeState)
            .where(and_(UserKnowledgeState.user_id == user_id, UserKnowledgeState.point_id == point_id))
            .with_for_update()
        )
        if existing is None:
            raise
        existing.mastery_score = mastery_score
        existing.confidence = confidence
        existing.last_activity_at = now
        existing.updated_at = now
        db.flush()


@dataclass(frozen=True)
class DiagnosticSubmitResult:
    response_result: dict
    completed_payload: dict
    diagnostic_test_id: str
    stats: dict


def handle_diagnostic_submit(db: Session, *, user_id: int, payload: DiagnosticSubmitPayload) -> DiagnosticSubmitResult:
    now = _now()
    test = db.scalar(
        select(DiagnosticTest)
        .where(and_(DiagnosticTest.id == payload.diagnostic_test_id, DiagnosticTest.user_id == user_id))
        .with_for_update()
    )
    if test is None:
        raise _error(status.HTTP_404_NOT_FOUND, "diagnostic_test_not_found", "诊断不存在或不属于当前用户")
    if test.completed_at is not None:
        raise _error(status.HTTP_409_CONFLICT, "diagnostic_test_completed", "诊断已经提交")

    seed_rows = load_seed_questions(db)
    seed_uids = [item.question_uid for item, _question in seed_rows]
    answers_by_uid = {answer.question_uid: answer for answer in payload.answers}
    if set(answers_by_uid) != set(seed_uids):
        raise _error(status.HTTP_404_NOT_FOUND, "diagnostic_question_not_found", "诊断题目不匹配", field="answers")

    correct_count = 0
    point_stats: dict[str, dict[str, int]] = {}
    completed_answers: dict[str, dict] = {}
    for item, question in seed_rows:
        answer_payload = answers_by_uid[item.question_uid]
        selected = _normalize_selected(answer_payload.selected)
        correct = selected == _normalize_selected(question.answer)
        correct_count += 1 if correct else 0
        for point_id in question.point_ids or []:
            bucket = point_stats.setdefault(str(point_id), {"correct": 0, "total": 0})
            bucket["total"] += 1
            bucket["correct"] += 1 if correct else 0

        db.add(
            DiagnosticAnswer(
                test_id=test.id,
                question_uid=question.question_uid,
                sequence_number=item.sequence_number,
                user_answer={"selected": selected},
                correct=correct,
                time_spent_ms=int(answer_payload.time_spent_ms or 0),
                submitted_at=now,
            )
        )
        completed_answers[question.question_uid] = {
            "selected": selected,
            "correct": correct,
            "correct_answer": _normalize_selected(question.answer),
        }

    score = Decimal(correct_count) / Decimal(len(seed_rows)) * Decimal("100")
    stats = {
        "correct_count": correct_count,
        "question_count": len(seed_rows),
        "score": float(score),
        "by_point": point_stats,
    }
    test.completed_at = now
    test.score = score
    test.stats_json = stats

    for point_id, bucket in point_stats.items():
        _upsert_mastery(
            db,
            user_id=user_id,
            point_id=point_id,
            mastery_score=_mastery_value(bucket["correct"], bucket["total"]),
            confidence=Decimal("0.650"),
            now=now,
        )

    db.flush()
    return DiagnosticSubmitResult(
        response_result={"diagnostic_test_id": str(test.id), "score": float(score), "correct_count": correct_count},
        completed_payload={
            "phase": "basic",
            "diagnostic_test_id": str(test.id),
            "questions": [
                _question_payload(item.sequence_number, question, difficulty=item.difficulty)
                for item, question in seed_rows
            ],
            "answers": completed_answers,
            "stats": stats,
            "submitted_at": now.isoformat(),
        },
        diagnostic_test_id=str(test.id),
        stats=stats,
    )
