from __future__ import annotations

from app.cards.question_card import QuestionCardSubmitPayload
from app.generators.question import QuestionGenerator, QuestionInput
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
    return QuestionGenerator().generate_practice_card(
        QuestionInput.from_practice(session=session, question=question, sequence_number=sequence_number)
    )
