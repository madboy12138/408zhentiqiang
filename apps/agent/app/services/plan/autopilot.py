from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Thread, UserProfile
from app.services.thread_events import emit_assistant_message


AUTOPILOT_DISABLE_KEYWORDS = (
    "关掉自动计划",
    "关闭自动计划",
    "取消自动计划",
    "停掉自动计划",
    "不想要自动规划",
)


def is_disable_autopilot_intent(text: str) -> bool:
    normalized = str(text or "").strip()
    return any(keyword in normalized for keyword in AUTOPILOT_DISABLE_KEYWORDS)


def handle_autopilot_control_intent(
    db: Session,
    *,
    user_id: int,
    thread: Thread,
    text: str,
) -> bool:
    if not is_disable_autopilot_intent(text):
        return False
    profile = db.get(UserProfile, user_id)
    if profile is None or profile.plan_autopilot_adopted_at is None:
        return False
    profile.plan_autopilot_adopted_at = None
    emit_assistant_message(
        db,
        thread=thread,
        content=[
            {
                "type": "text",
                "text": "已关闭自动计划。后续不会在周日自动生成下周计划;需要时可以再对我说重新开启自动计划。",
            }
        ],
    )
    return True
