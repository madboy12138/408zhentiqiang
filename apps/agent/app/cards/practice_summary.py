from __future__ import annotations

from uuid import uuid4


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
) -> dict:
    accuracy = float(correct / total) if total else 0.0
    return {
        "type": "card",
        "card_id": str(uuid4()),
        "card_type": PRACTICE_SUMMARY_CARD_TYPE,
        "card_version": PRACTICE_SUMMARY_CARD_VERSION,
        "state": "completed",
        "payload": {
            "session_id": session_id,
            "plan_task_id": plan_task_id,
            "plan_task_title": plan_task_title,
            "correct": int(correct),
            "total": int(total),
            "accuracy": accuracy,
            "time_spent_ms": int(time_spent_ms),
            "wrong_question_uids": wrong_question_uids,
            "wrong_book_added": int(wrong_book_added),
            "next_suggestion": "返回首页查看下一项计划任务。",
        },
        "actions": [{"action_id": "back_to_home", "label": "返回首页", "kind": "primary", "handler": "client"}],
        "meta": {"source": "system", "journey": "journey_5_practice"},
    }
