from __future__ import annotations

from uuid import uuid4

from app.cards.question_card import (
    QUESTION_CARD_TYPE,
    QUESTION_CARD_VERSION,
    QuestionCardSubmitPayload,
)
from app.models import PracticeSession, Question


# v2.3 附录 B.4：practice_question 已合并到 question_card，常量保留作历史归档检索使用。
PRACTICE_QUESTION_CARD_TYPE = "practice_question"
PRACTICE_QUESTION_CARD_VERSION = "1.0"

PracticeQuestionSubmitPayload = QuestionCardSubmitPayload


def build_practice_question_card(
    *,
    session: PracticeSession,
    question: Question,
    sequence_number: int,
) -> dict:
    return {
        "type": "card",
        "card_id": str(uuid4()),
        "card_type": QUESTION_CARD_TYPE,
        "card_version": QUESTION_CARD_VERSION,
        "state": "active",
        "payload": {
            "context": "practice",
            "mode": "practice",
            "session_id": str(session.id),
            "plan_task_id": str(session.plan_task_id) if session.plan_task_id else None,
            "sequence_number": int(sequence_number),
            "total_questions": int(session.total_questions),
            "question_uid": question.question_uid,
            "exam_code": question.exam_code,
            "section": str(question.section or "").upper(),
            "title": question.title,
            "stem": question.stem,
            "options": question.options or [],
            "point_ids": question.point_ids or [],
        },
        "actions": [{"action_id": "submit", "label": "提交", "kind": "primary", "handler": "server"}],
        "meta": {"source": "system", "journey": "journey_5_practice", "exam_code": question.exam_code},
    }
