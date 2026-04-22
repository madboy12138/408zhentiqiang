from __future__ import annotations

from uuid import NAMESPACE_URL, uuid5


HOME_ASK_AGENT_CARD_TYPE = "home_ask_agent_card"
HOME_ASK_AGENT_CARD_VERSION = "1.0"


def build_home_ask_agent_card(*, user_id: int) -> dict:
    card_id = uuid5(NAMESPACE_URL, f"kaoyan-agent/home-ask-agent/{int(user_id)}")
    return {
        "type": "card",
        "card_id": str(card_id),
        "card_type": HOME_ASK_AGENT_CARD_TYPE,
        "card_version": HOME_ASK_AGENT_CARD_VERSION,
        "state": "active",
        "payload": {
            "title": "向 Agent 自由提问",
            "hint": "问计划、问掌握度、问考纲，都可以。",
        },
        "actions": [
            {
                "action_id": "ask_agent",
                "label": "问 Agent",
                "kind": "primary",
                "handler": "server",
            }
        ],
        "pinned": True,
        "meta": {"source": "system", "journey": "journey_7_inline_question"},
    }
