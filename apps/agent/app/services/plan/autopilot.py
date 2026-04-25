from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Thread, UserProfile
from app.services.plan.dialog_hooks import emit_plan_dialog_hook, has_recent_plan_dialog_hook


AUTOPILOT_DISABLE_KEYWORDS = (
    "关掉自动计划",
    "关闭自动计划",
    "取消自动计划",
    "停掉自动计划",
    "不想要自动规划",
)
AUTOPILOT_DISABLE_CONFIRM_KEYWORDS = (
    "确认关闭",
    "确定关闭",
    "确认关掉",
    "先暂停",
    "暂停一段时间",
    "手动生成",
    "每周一来手动",
    "不自动生成",
)


def is_disable_autopilot_intent(text: str) -> bool:
    normalized = str(text or "").strip()
    return any(keyword in normalized for keyword in AUTOPILOT_DISABLE_KEYWORDS)


def _is_disable_autopilot_confirmation(text: str) -> bool:
    normalized = str(text or "").strip()
    return any(keyword in normalized for keyword in AUTOPILOT_DISABLE_CONFIRM_KEYWORDS)


def handle_autopilot_control_intent(
    db: Session,
    *,
    user_id: int,
    thread: Thread,
    text: str,
) -> bool:
    profile = db.get(UserProfile, user_id)
    if profile is None or profile.plan_autopilot_adopted_at is None:
        return False
    if has_recent_plan_dialog_hook(
        db,
        thread=thread,
        scenario="close_autopilot_clarification",
    ) and _is_disable_autopilot_confirmation(text):
        profile.plan_autopilot_adopted_at = None
        emit_plan_dialog_hook(
            db,
            user_id=user_id,
            thread=thread,
            scenario="close_autopilot_clarification",
            trigger="autopilot_disabled",
            signature="confirmed",
            context={"user_text": text},
        )
        return True
    if not is_disable_autopilot_intent(text):
        return False
    return emit_plan_dialog_hook(
        db,
        user_id=user_id,
        thread=thread,
        scenario="close_autopilot_clarification",
        trigger="user_requested_disable",
        signature="requested",
        context={"user_text": text},
    )
