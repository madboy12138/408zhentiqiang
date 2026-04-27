"""Onboarding picture state.

state 由 SelfAssessment、UserProfile 和 user_profile.onboarding_meta 中的
pending_proposals / profile_beliefs / dialogue_meta 拼装。它只描述当前画像，不负责提交决策。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.models import SelfAssessment, UserProfile
from app.services.onboarding.stage import LEVELS, OnboardingStage


PROFILE_FIELDS = (
    "daily_minutes_weekday",
    "daily_minutes_weekend",
    "learning_mode",
    "primary_subject",
    "exam_year",
)

BELIEF_FIELD_KEYS = (
    "sections.DS",
    "sections.CO",
    "sections.OS",
    "sections.CN",
    *PROFILE_FIELDS,
)

PLAN_REQUIRED_FACT_SOURCES = {"user_explicit", "user_implied_confirmed"}
DIALOGUE_TOPICS = {"sections", "time", "mode", "primary", "year", "action"}


def default_dialogue_meta() -> dict[str, Any]:
    return {
        "recent_focus_count": {},
        "no_progress_streak": 0,
        "last_assistant_topic": None,
    }


@dataclass(frozen=True)
class ProfileBelief:
    value: Any
    confidence: str
    source: str
    evidence_span: str
    updated_turn_id: str | None
    usable_for_plan: bool


@dataclass
class OnboardingState:
    sections: dict[str, Optional[str]] = field(
        default_factory=lambda: {"DS": None, "CO": None, "OS": None, "CN": None}
    )
    daily_minutes_weekday: Optional[int] = None
    daily_minutes_weekend: Optional[int] = None
    learning_mode: Optional[str] = None
    primary_subject: Optional[str] = None
    exam_year: Optional[int] = None

    # 仅作为画像阶段提示使用，不参与回复分支或写库决策。
    current_stage: OnboardingStage = OnboardingStage.WELCOME

    # Flat map: "sections.DS" / "daily_minutes_weekday" -> proposal dict.
    pending_proposals: dict[str, dict[str, Any]] = field(default_factory=dict)

    # Flat map: "sections.DS" / "daily_minutes_weekday" -> ProfileBelief.
    beliefs: dict[str, ProfileBelief] = field(default_factory=dict)

    dialogue_meta: dict[str, Any] = field(default_factory=default_dialogue_meta)

    def missing_sections(self) -> list[str]:
        return [section for section in SECTIONS if self.sections.get(section) is None]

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

    def profile_values(self) -> dict[str, Any]:
        return {field_name: getattr(self, field_name) for field_name in PROFILE_FIELDS}

    def value_for_field(self, field_name: str) -> Any:
        if field_name.startswith("sections."):
            section = field_name.split(".", 1)[1]
            return self.sections.get(section)
        if field_name in PROFILE_FIELDS:
            return getattr(self, field_name)
        return None

    def to_picture_dict(self) -> dict[str, Any]:
        sections: dict[str, dict[str, Any]] = {}
        for section in SECTIONS:
            field_name = f"sections.{section}"
            sections[section] = _picture_item(
                value=self.sections.get(section),
                pending=self.pending_proposals.get(field_name),
            )

        profile: dict[str, dict[str, Any]] = {}
        for field_name in PROFILE_FIELDS:
            profile[field_name] = _picture_item(
                value=getattr(self, field_name),
                pending=self.pending_proposals.get(field_name),
            )

        return {
            "sections": sections,
            "profile": profile,
            "stage_hint": self.current_stage.value,
        }

    def render_picture_state(self) -> str:
        """YAML-ish 半结构化文本，供 Master LLM 读取。"""
        lines = ["sections:"]
        for section in SECTIONS:
            item = self.to_picture_dict()["sections"][section]
            lines.extend(_render_picture_item(f"  {section}", item))
        lines.append("profile:")
        for field_name in PROFILE_FIELDS:
            item = self.to_picture_dict()["profile"][field_name]
            lines.extend(_render_picture_item(f"  {field_name}", item))
        lines.append(f"stage_hint: {self.current_stage.value}")
        return "\n".join(lines)

    def to_summary_dict(self) -> dict[str, Any]:
        """脚本和调试输出使用的紧凑视图。"""
        return {
            "sections": {key: value for key, value in self.sections.items() if value is not None},
            "profile": {
                key: value
                for key, value in self.profile_values().items()
                if value is not None
            },
            "missing_sections": self.missing_sections(),
            "missing_profile": self.missing_profile(),
            "pending_proposals": dict(self.pending_proposals),
            "dialogue_meta": serialize_dialogue_meta(self.dialogue_meta),
            "stage_hint": self.current_stage.value,
        }


def _picture_item(*, value: Any, pending: dict[str, Any] | None) -> dict[str, Any]:
    if isinstance(pending, dict):
        return {
            "status": "pending",
            "value": pending.get("value"),
            "current_value": value,
            "evidence": pending.get("evidence"),
            "turns_remaining": pending.get("turns_remaining"),
        }
    if value is not None:
        return {"status": "known", "value": value}
    return {"status": "unknown", "value": None}


def _render_picture_item(prefix: str, item: dict[str, Any]) -> list[str]:
    lines = [f"{prefix}:"]
    lines.append(f"{prefix}  status: {item.get('status')}")
    if item.get("status") == "pending":
        lines.append(f"{prefix}  proposed_value: {_yaml_scalar(item.get('value'))}")
        lines.append(f"{prefix}  current_value: {_yaml_scalar(item.get('current_value'))}")
        if item.get("evidence"):
            lines.append(f"{prefix}  evidence: {_yaml_scalar(item.get('evidence'))}")
        if item.get("turns_remaining") is not None:
            lines.append(f"{prefix}  turns_remaining: {item.get('turns_remaining')}")
    else:
        lines.append(f"{prefix}  value: {_yaml_scalar(item.get('value'))}")
    return lines


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    text = str(value)
    if any(ch in text for ch in ":#{}[]\n"):
        return repr(text)
    return text


def load_state(db: Session, *, user_id: int) -> OnboardingState:
    state = OnboardingState()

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

    profile = db.get(UserProfile, user_id)
    if profile is not None:
        state.daily_minutes_weekday = profile.daily_minutes_weekday
        state.daily_minutes_weekend = profile.daily_minutes_weekend
        state.learning_mode = profile.learning_mode
        state.primary_subject = profile.primary_subject
        state.exam_year = profile.exam_year
        meta = profile.onboarding_meta if isinstance(profile.onboarding_meta, dict) else {}
        pending = meta.get("pending_proposals")
        state.pending_proposals = pending if isinstance(pending, dict) else {}
        state.beliefs = _parse_profile_beliefs(meta.get("profile_beliefs"))
        state.dialogue_meta = parse_dialogue_meta(meta.get("dialogue_meta"))

    state.current_stage = derive_stage_hint(state)
    return state


def persist_meta(
    db: Session,
    *,
    user_id: int,
    pending_proposals: dict[str, dict[str, Any]],
    profile_beliefs: dict[str, ProfileBelief],
    dialogue_meta: dict[str, Any],
) -> None:
    profile = db.get(UserProfile, user_id)
    if profile is None:
        return
    profile.onboarding_meta = {
        "pending_proposals": dict(pending_proposals),
        "profile_beliefs": serialize_profile_beliefs(profile_beliefs),
        "dialogue_meta": serialize_dialogue_meta(dialogue_meta),
    }


def serialize_profile_beliefs(beliefs: dict[str, ProfileBelief]) -> dict[str, dict[str, Any]]:
    return {
        field_name: asdict(belief)
        for field_name, belief in beliefs.items()
        if field_name in BELIEF_FIELD_KEYS and isinstance(belief, ProfileBelief)
    }


def serialize_dialogue_meta(raw: dict[str, Any] | None) -> dict[str, Any]:
    return parse_dialogue_meta(raw)


def parse_dialogue_meta(raw: Any) -> dict[str, Any]:
    meta = default_dialogue_meta()
    if not isinstance(raw, dict):
        return meta

    try:
        recent_raw = raw.get("recent_focus_count")
        if isinstance(recent_raw, dict):
            recent: dict[str, int] = {}
            for topic, count in recent_raw.items():
                topic_key = str(topic or "").strip()
                if topic_key not in DIALOGUE_TOPICS:
                    continue
                value = int(count)
                if value > 0:
                    recent[topic_key] = value
            meta["recent_focus_count"] = recent

        streak = int(raw.get("no_progress_streak") or 0)
        meta["no_progress_streak"] = max(0, streak)

        last_topic = raw.get("last_assistant_topic")
        last_topic_key = str(last_topic or "").strip()
        meta["last_assistant_topic"] = last_topic_key if last_topic_key in DIALOGUE_TOPICS else None
    except (TypeError, ValueError):
        return default_dialogue_meta()

    return meta


def _parse_profile_beliefs(raw: Any) -> dict[str, ProfileBelief]:
    if not isinstance(raw, dict):
        return {}
    beliefs: dict[str, ProfileBelief] = {}
    try:
        for field_name, item in raw.items():
            if field_name not in BELIEF_FIELD_KEYS or not isinstance(item, dict):
                continue
            beliefs[field_name] = ProfileBelief(
                value=item.get("value"),
                confidence=str(item.get("confidence") or "low"),
                source=str(item.get("source") or ""),
                evidence_span=str(item.get("evidence_span") or ""),
                updated_turn_id=(
                    str(item.get("updated_turn_id"))
                    if item.get("updated_turn_id") is not None
                    else None
                ),
                usable_for_plan=bool(item.get("usable_for_plan")),
            )
    except (TypeError, ValueError):
        return {}
    return beliefs


def is_complete_picture(state: OnboardingState) -> bool:
    for field_name in BELIEF_FIELD_KEYS:
        belief = state.beliefs.get(field_name)
        if belief is None:
            return False
        if belief.source == "system_default" or not belief.usable_for_plan:
            return False
    return True


def is_ready_for_initial_plan(state: OnboardingState) -> bool:
    for section in SECTIONS:
        belief = state.beliefs.get(f"sections.{section}")
        if belief is None or belief.source not in PLAN_REQUIRED_FACT_SOURCES:
            return False
        if not belief.usable_for_plan:
            return False

    exam_year = state.beliefs.get("exam_year")
    if exam_year is None or exam_year.source not in PLAN_REQUIRED_FACT_SOURCES:
        return False
    if not exam_year.usable_for_plan:
        return False

    for field_name in ("daily_minutes_weekday", "daily_minutes_weekend", "learning_mode"):
        belief = state.beliefs.get(field_name)
        if belief is None or not belief.usable_for_plan:
            return False

    learning_mode = state.beliefs.get("learning_mode")
    if learning_mode is not None and learning_mode.value == "sequential":
        primary_subject = state.beliefs.get("primary_subject")
        if primary_subject is None or not primary_subject.usable_for_plan:
            return False

    return True


def derive_stage_hint(state: OnboardingState) -> OnboardingStage:
    if state.missing_sections():
        return OnboardingStage.COLLECT_SECTIONS
    missing_profile = state.missing_profile()
    if "daily_minutes_weekday" in missing_profile or "daily_minutes_weekend" in missing_profile:
        return OnboardingStage.COLLECT_TIME
    if "learning_mode" in missing_profile or "primary_subject" in missing_profile:
        return OnboardingStage.COLLECT_MODE
    if "exam_year" in missing_profile:
        return OnboardingStage.COLLECT_YEAR
    return OnboardingStage.READY
