from __future__ import annotations

from uuid import uuid4


WRONG_BOOK_CARD_TYPE = "wrong_book_card"
WRONG_BOOK_CARD_VERSION = "1.0"


def build_wrong_book_card(
    *,
    due_today_count: int,
    total_open_count: int,
    recent_added_count: int = 0,
) -> dict:
    state = "active" if int(total_open_count or 0) > 0 else "dismissed"
    actions = []
    if state == "active":
        actions.append(
            {
                "action_id": "start_review",
                "label": "开始复习",
                "kind": "primary",
                "handler": "server",
            }
        )

    return {
        "type": "card",
        "card_id": str(uuid4()),
        "card_type": WRONG_BOOK_CARD_TYPE,
        "card_version": WRONG_BOOK_CARD_VERSION,
        "state": state,
        "payload": {
            "due_today_count": int(due_today_count or 0),
            "total_open_count": int(total_open_count or 0),
            "recent_added_count": max(int(recent_added_count or 0), 0),
        },
        "actions": actions,
        "meta": {"source": "system", "journey": "journey_6_wrong_review"},
    }
