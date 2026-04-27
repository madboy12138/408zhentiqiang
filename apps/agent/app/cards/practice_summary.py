from __future__ import annotations

from app.generators.summary import PracticeSummaryInput, SummaryGenerator


# v2.3 附录 B.5：practice_summary 已合并到 session_summary，常量保留作历史归档检索使用。
PRACTICE_SUMMARY_CARD_TYPE = "practice_summary"
PRACTICE_SUMMARY_CARD_VERSION = "1.0"


def build_practice_summary_card(
    *,
    session_id: str,
    plan_task_id: str | None,
    plan_task_title: str | None,
    correct: int,
    total: int,
    time_spent_ms: int,
    wrong_question_uids: list[str],
    wrong_book_added: int,
    next_suggestion: str | None = None,
    review_task_candidate: dict | None = None,
) -> dict:
    return SummaryGenerator().generate_practice_card(
        PracticeSummaryInput(
            session_id=session_id,
            plan_task_id=plan_task_id,
            plan_task_title=plan_task_title,
            correct=int(correct),
            total=int(total),
            time_spent_ms=int(time_spent_ms),
            wrong_question_uids=wrong_question_uids,
            wrong_book_added=int(wrong_book_added),
            next_suggestion=next_suggestion,
            review_task_candidate=review_task_candidate,
        )
    )
