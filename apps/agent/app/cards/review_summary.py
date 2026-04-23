from __future__ import annotations

from uuid import uuid4

from app.cards.session_summary import SESSION_SUMMARY_CARD_TYPE, SESSION_SUMMARY_CARD_VERSION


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
    accuracy = float(correct / total) if total else 0.0
    return {
        "type": "card",
        "card_id": str(uuid4()),
        "card_type": SESSION_SUMMARY_CARD_TYPE,
        "card_version": SESSION_SUMMARY_CARD_VERSION,
        "state": "active",
        "payload": {
            "mode": "review_summary",
            "session_id": session_id,
            "plan_task_id": plan_task_id,
            "plan_task_title": plan_task_title,
            "correct": int(correct),
            "total": int(total),
            "accuracy": accuracy,
            "time_spent_ms": int(time_spent_ms),
            "mastered_added": int(mastered_added),
            "wrong_question_uids": wrong_question_uids,
            "new_next_review_summary": new_next_review_summary,
        },
        "actions": [{"action_id": "back_to_home", "label": "返回首页", "kind": "primary", "handler": "client"}],
        "meta": {"source": "system", "journey": "journey_6_wrong_review"},
    }
