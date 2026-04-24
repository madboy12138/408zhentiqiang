from __future__ import annotations

from app.cards.question_card import QuestionCardSubmitPayload
from app.generators.question import QuestionGenerator, QuestionInput
from app.models import Question, ReviewSession, WrongBookItem


# v2.3 附录 B.4：review_question 已合并到 question_card，常量保留作历史归档检索使用。
REVIEW_QUESTION_CARD_TYPE = "review_question"
REVIEW_QUESTION_CARD_VERSION = "1.0"

ReviewQuestionSubmitPayload = QuestionCardSubmitPayload


def build_review_question_card(
    *,
    session: ReviewSession,
    wrong_book_item: WrongBookItem,
    question: Question,
    sequence_number: int,
    previous_attempt: dict | None,
) -> dict:
    return QuestionGenerator().generate_review_card(
        QuestionInput.from_review(
            session=session,
            wrong_book_item=wrong_book_item,
            question=question,
            sequence_number=sequence_number,
            previous_attempt=previous_attempt,
        )
    )
