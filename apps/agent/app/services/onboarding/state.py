"""OnboardingState：对话期内的全部 FSM 状态视图。

state 由 UserProfile + SelfAssessment 行 + 新增的 user_profile.onboarding_meta 字段拼装。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.models import SelfAssessment, UserProfile
from app.services.onboarding.stage import LEVELS, OnboardingStage


@dataclass
class OnboardingState:
    # 已 commit 字段（含 extracted + auto_filled）
    sections: dict[str, Optional[str]] = field(
        default_factory=lambda: {"DS": None, "CO": None, "OS": None, "CN": None}
    )
    daily_minutes_weekday: Optional[int] = None
    daily_minutes_weekend: Optional[int] = None
    learning_mode: Optional[str] = None
    primary_subject: Optional[str] = None
    exam_year: Optional[int] = None

    # FSM 当前阶段
    current_stage: OnboardingStage = OnboardingStage.WELCOME

    # 审计：哪些字段是 LLM 兜底的
    auto_filled_fields: list[str] = field(default_factory=list)

    # 暂存的 propose 池（用户全模糊但无完成意图时）
    pending_propose: Optional[dict] = None

    # 上一轮持久化的 reject 字段名集合（跨轮跟踪）；本轮再次 reject 同字段即 recurring。
    # 字段被本轮 commit / auto_filled 后会从该列表移出（视为已修复）。
    recently_rejected_fields: list[str] = field(default_factory=list)

    # ---- 派生字段 ----

    def missing_sections(self) -> list[str]:
        return [s for s in SECTIONS if self.sections.get(s) is None]

    def missing_profile(self) -> list[str]:
        missing: list[str] = []
        if self.daily_minutes_weekday is None:
            missing.append("daily_minutes_weekday")
        if self.daily_minutes_weekend is None:
            missing.append("daily_minutes_weekend")
        if self.learning_mode is None:
            missing.append("learning_mode")
        elif self.learning_mode == "sequential" and not self.primary_subject:
            missing.append("primary_subject")
        if self.exam_year is None:
            missing.append("exam_year")
        return missing

    def is_fully_collected(self) -> bool:
        return not self.missing_sections() and not self.missing_profile()

    def to_summary_dict(self) -> dict:
        """供 LLM prompt 注入使用，仅包含已 filled 字段。"""
        return {
            "sections": {k: v for k, v in self.sections.items() if v is not None},
            "profile": {
                k: v
                for k, v in {
                    "daily_minutes_weekday": self.daily_minutes_weekday,
                    "daily_minutes_weekend": self.daily_minutes_weekend,
                    "learning_mode": self.learning_mode,
                    "primary_subject": self.primary_subject,
                    "exam_year": self.exam_year,
                }.items()
                if v is not None
            },
            "missing_sections": self.missing_sections(),
            "missing_profile": self.missing_profile(),
            "auto_filled_fields": list(self.auto_filled_fields),
        }


# ---- load / persist ----


def load_state(db: Session, *, user_id: int) -> OnboardingState:
    """从 UserProfile + SelfAssessment + onboarding_meta 拼装 state。"""
    state = OnboardingState()

    # sections
    rows = db.scalars(
        select(SelfAssessment).where(
            and_(
                SelfAssessment.user_id == user_id,
                SelfAssessment.exam_code == SELF_ASSESSMENT_EXAM_CODE,
            )
        )
    ).all()
    for row in rows:
        if row.section in state.sections and row.self_level in LEVELS:
            state.sections[row.section] = row.self_level

    # profile
    profile = db.get(UserProfile, user_id)
    if profile is not None:
        state.daily_minutes_weekday = profile.daily_minutes_weekday
        state.daily_minutes_weekend = profile.daily_minutes_weekend
        state.learning_mode = profile.learning_mode
        state.primary_subject = profile.primary_subject
        state.exam_year = profile.exam_year
        meta = profile.onboarding_meta if isinstance(profile.onboarding_meta, dict) else {}
        state.auto_filled_fields = list(meta.get("auto_filled_fields") or [])
        pending = meta.get("pending_propose")
        state.pending_propose = pending if isinstance(pending, dict) else None
        state.recently_rejected_fields = list(meta.get("recently_rejected_fields") or [])

    state.current_stage = _derive_current_stage(state)
    return state


def persist_meta(
    db: Session,
    *,
    user_id: int,
    auto_filled_fields: list[str],
    pending_propose: Optional[dict],
    recently_rejected_fields: Optional[list[str]] = None,
) -> None:
    """持久化 audit + propose 池 + 跨轮 reject 跟踪到 user_profile.onboarding_meta。"""
    profile = db.get(UserProfile, user_id)
    if profile is None:
        # profile 应由上游 _upsert_user_profile 已创建；防御性：跳过
        return
    profile.onboarding_meta = {
        "auto_filled_fields": list(auto_filled_fields),
        "pending_propose": pending_propose if pending_propose else None,
        "recently_rejected_fields": list(recently_rejected_fields or []),
    }


def _derive_current_stage(state: OnboardingState) -> OnboardingStage:
    """看缺什么决定下一个 stage。Q1 决策：不再有 CONFIRM_PROFILE。"""
    if state.missing_sections():
        return OnboardingStage.COLLECT_SECTIONS
    if state.daily_minutes_weekday is None or state.daily_minutes_weekend is None:
        return OnboardingStage.COLLECT_TIME
    if state.learning_mode is None or (
        state.learning_mode == "sequential" and not state.primary_subject
    ):
        return OnboardingStage.COLLECT_MODE
    if state.exam_year is None:
        return OnboardingStage.COLLECT_YEAR
    return OnboardingStage.READY
