from __future__ import annotations

from app.generators.summary import ReviewSummaryInput, SummaryGenerator


# v2.3 附录 B.5：review_summary 已合并到 session_summary，常量保留作历史归档检索使用。
REVIEW_SUMMARY_CARD_TYPE = "review_summary"
REVIEW_SUMMARY_CARD_VERSION = "1.0"


def build_review_summary_card(
    *,
    session_id: str,
    plan_task_id: str | None,
    plan_task_title: str | None,
    correct: int,
    total: int,
    time_spent_ms: int,
    mastered_added: int,
    wrong_question_uids: list[str],
    new_next_review_summary: str,
) -> dict:
    return SummaryGenerator().generate_review_card(
        ReviewSummaryInput(
            session_id=session_id,
            plan_task_id=plan_task_id,
            plan_task_title=plan_task_title,
            correct=int(correct),
            total=int(total),
            time_spent_ms=int(time_spent_ms),
            mastered_added=int(mastered_added),
            wrong_question_uids=wrong_question_uids,
            new_next_review_summary=new_next_review_summary,
        )
    )
