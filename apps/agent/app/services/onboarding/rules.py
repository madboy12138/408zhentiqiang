"""apply_extraction：纯 Python，把 LLM 抽取结果转换成 StateTransition。

设计：artifacts/onboarding-llm-experiment/B_plus_design.md §7-§8

任何分支都不调 LLM、不写 DB——只用 state + extraction 决定本轮要做什么。
让所有 v1-v5 踩过的坑变成 ms 级单元测试。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Iterable, Optional

from .aliases import normalize_level, normalize_section
from app.cards.self_assessment import SECTIONS
from app.services.onboarding.stage import LEVEL_RANK, OnboardingStage, SECTION_ORDER
from app.services.onboarding.state import OnboardingState
from app.services.onboarding.time_context import (
    default_exam_year,
    today_shanghai,
    valid_exam_years,
)


# ---------- LLM 抽取结果（structured） ----------


@dataclass
class ExtractionResult:
    """LLM #1 抽取产物。empty() 用于 LLM 失败时的兜底。"""

    fields: dict[str, Any] = field(default_factory=dict)
    intent: str = "none"
    ambiguity_flags: list[str] = field(default_factory=list)
    rejected_field_names: list[str] = field(default_factory=list)

    @classmethod
    def empty(cls) -> "ExtractionResult":
        return cls(fields={}, intent="none", ambiguity_flags=[], rejected_field_names=[])


# ---------- 输出：StateTransition ----------


@dataclass
class StateTransition:
    """apply_extraction 产物，给 reply / persist 层使用。"""

    committed: dict[str, Any] = field(default_factory=dict)        # 强 commit 字段
    auto_filled: dict[str, Any] = field(default_factory=dict)      # 软 commit 字段（兜底+告知）
    rejected: list[tuple[str, str]] = field(default_factory=list)  # (field_name, hint)
    pending_propose: Optional[dict] = None                         # 暂存的 propose 池
    next_stage: OnboardingStage = OnboardingStage.WELCOME
    auto_filled_reasons: list[str] = field(default_factory=list)   # 审计 reason
    intent: str = "none"
    # 字段从已有值被覆盖：{"sections": {DS: (old, new)}, "profile": {weekday: (old, new)}}
    # 仅当 state 当前值非空、本轮 commit 新值且新值 ≠ 旧值时记录；同值重申、首次设置、auto_filled 不进。
    updates: dict[str, dict[str, tuple]] = field(default_factory=dict)
    # 本轮 rejected 字段中，上一轮也被拒过的（连续两轮）→ reply 须换措辞避免复读
    recurring_rejected: list[str] = field(default_factory=list)

    def has_changes(self) -> bool:
        return bool(self.committed) or bool(self.auto_filled) or bool(self.rejected)


# ---------- 字段质量校验 ----------


_VALID_MODES = {"sequential", "parallel"}


def _section_pair(item: Any) -> Optional[tuple[str, str]]:
    if not isinstance(item, dict):
        return None
    section = normalize_section(item.get("section"))
    level = normalize_level(item.get("level"))
    if section is None or level is None:
        return None
    return section, level


def _coerce_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _validate_minutes(value: Any) -> tuple[bool, Optional[int]]:
    n = _coerce_int(value)
    if n is None:
        return False, None
    if 60 <= n <= 720:
        return True, n
    return False, None


def _validate_year(value: Any, *, today: date) -> tuple[bool, Optional[int]]:
    n = _coerce_int(value)
    if n is None:
        return False, None
    if n in set(valid_exam_years(today)):
        return True, n
    return False, None


# ---------- 默认值 + 智能模式升级 ----------


def _default_minutes(field_name: str) -> int:
    return 120 if field_name == "daily_minutes_weekday" else 180


def _default_year(today: date) -> int:
    # B+ 设计：默认 today.year + 1，若不可行则回退到最早合理年份
    return default_exam_year(today)


def smart_mode_proposal(state_sections: dict[str, Optional[str]]) -> dict:
    """Q4 决策：永远建议 sequential，主攻最薄弱科。

    多个科同 level 时按 408 常规学习顺序选：DS → CO → OS → CN。
    sections 里 None 视作 'none'（最薄弱）。
    """
    def rank(section: str) -> tuple[int, int]:
        level = state_sections.get(section) or "none"
        return (LEVEL_RANK.get(level, 0), SECTION_ORDER.index(section))

    weakest = min(SECTION_ORDER, key=rank)
    return {"learning_mode": "sequential", "primary_subject": weakest}


def _missing_after(state: OnboardingState, committed: dict, auto_filled: dict) -> dict:
    """合并 state + 本轮新增后还缺的字段（用于 stop_signal_with_missing 兜底）。"""
    sections = dict(state.sections)
    for sec, lvl in (committed.get("sections") or {}).items():
        sections[sec] = lvl
    for sec, lvl in (auto_filled.get("sections") or {}).items():
        sections[sec] = lvl

    profile = {
        "daily_minutes_weekday": state.daily_minutes_weekday,
        "daily_minutes_weekend": state.daily_minutes_weekend,
        "learning_mode": state.learning_mode,
        "primary_subject": state.primary_subject,
        "exam_year": state.exam_year,
    }
    profile.update(committed.get("profile") or {})
    profile.update(auto_filled.get("profile") or {})

    missing_sections = [s for s in SECTIONS if sections.get(s) is None]
    missing_profile = []
    if profile.get("daily_minutes_weekday") is None:
        missing_profile.append("daily_minutes_weekday")
    if profile.get("daily_minutes_weekend") is None:
        missing_profile.append("daily_minutes_weekend")
    if profile.get("learning_mode") is None:
        missing_profile.append("learning_mode")
    elif profile.get("learning_mode") == "sequential" and not profile.get("primary_subject"):
        missing_profile.append("primary_subject")
    if profile.get("exam_year") is None:
        missing_profile.append("exam_year")

    return {
        "sections_after": sections,
        "missing_sections": missing_sections,
        "profile_after": profile,
        "missing_profile": missing_profile,
    }


def _compute_stop_signal_defaults(
    state: OnboardingState, committed: dict, auto_filled: dict, *, today: date
) -> dict:
    """stop_signal_with_missing：把缺字段全部用合理默认补齐。"""
    snapshot = _missing_after(state, committed, auto_filled)
    fill: dict = {"sections": {}, "profile": {}}

    for sec in snapshot["missing_sections"]:
        fill["sections"][sec] = "none"

    for fname in snapshot["missing_profile"]:
        if fname == "daily_minutes_weekday":
            fill["profile"]["daily_minutes_weekday"] = _default_minutes(fname)
        elif fname == "daily_minutes_weekend":
            fill["profile"]["daily_minutes_weekend"] = _default_minutes(fname)
        elif fname == "exam_year":
            fill["profile"]["exam_year"] = _default_year(today)
        elif fname in ("learning_mode", "primary_subject"):
            # 走 smart proposal（Q4 默认 sequential + 最薄弱）
            mode_proposal = smart_mode_proposal(snapshot["sections_after"])
            fill["profile"]["learning_mode"] = mode_proposal["learning_mode"]
            fill["profile"]["primary_subject"] = mode_proposal["primary_subject"]

    return fill


def _compute_vague_defer_fill(
    state: OnboardingState, committed: dict, auto_filled: dict, *, today: date
) -> dict:
    """vague_defer：只填当前 stage 该问的那一类字段。

    与 _compute_stop_signal_defaults 不同：后者是用户明确终止信号（skip_to_plan /
    start_diagnostic），把所有缺字段一把全填；前者是用户在当前问题上含糊
    （"看你 / 先看看吧"），只针对当前 stage 该问的字段兜底，下一 stage 该问的
    字段留给后续轮次继续问。
    """
    snapshot = _missing_after(state, committed, auto_filled)
    fill: dict = {"sections": {}, "profile": {}}

    current_stage = state.current_stage

    if current_stage in (OnboardingStage.WELCOME, OnboardingStage.COLLECT_SECTIONS):
        for sec in snapshot["missing_sections"]:
            fill["sections"][sec] = "none"
    elif current_stage == OnboardingStage.COLLECT_TIME:
        for fname in snapshot["missing_profile"]:
            if fname == "daily_minutes_weekday":
                fill["profile"]["daily_minutes_weekday"] = _default_minutes(fname)
            elif fname == "daily_minutes_weekend":
                fill["profile"]["daily_minutes_weekend"] = _default_minutes(fname)
    elif current_stage == OnboardingStage.COLLECT_MODE:
        if (
            "learning_mode" in snapshot["missing_profile"]
            or "primary_subject" in snapshot["missing_profile"]
        ):
            mode_proposal = smart_mode_proposal(snapshot["sections_after"])
            fill["profile"]["learning_mode"] = mode_proposal["learning_mode"]
            fill["profile"]["primary_subject"] = mode_proposal["primary_subject"]
    elif current_stage == OnboardingStage.COLLECT_YEAR:
        if "exam_year" in snapshot["missing_profile"]:
            fill["profile"]["exam_year"] = _default_year(today)
    # READY / DONE_* / FREEFORM_ESCAPE 等不预期 vague_defer，留空 fill

    return fill


def _merge_fill(target: dict, fill: dict) -> None:
    """把 fill 合并进 target（committed 或 auto_filled）。"""
    if "sections" in fill and fill["sections"]:
        target.setdefault("sections", {}).update(fill["sections"])
    if "profile" in fill and fill["profile"]:
        target.setdefault("profile", {}).update(fill["profile"])


# ---------- next stage 决策 ----------


def _compute_next_stage(state: OnboardingState, committed: dict, auto_filled: dict) -> OnboardingStage:
    """看缺什么决定下一 stage。Q1：不再有 CONFIRM_PROFILE。"""
    snapshot = _missing_after(state, committed, auto_filled)
    if snapshot["missing_sections"]:
        return OnboardingStage.COLLECT_SECTIONS
    missing_profile = snapshot["missing_profile"]
    if "daily_minutes_weekday" in missing_profile or "daily_minutes_weekend" in missing_profile:
        return OnboardingStage.COLLECT_TIME
    if "learning_mode" in missing_profile or "primary_subject" in missing_profile:
        return OnboardingStage.COLLECT_MODE
    if "exam_year" in missing_profile:
        return OnboardingStage.COLLECT_YEAR
    return OnboardingStage.READY


# ---------- 主入口：apply_extraction ----------


def apply_extraction(
    state: OnboardingState,
    extraction: ExtractionResult,
    *,
    today: date | None = None,
) -> StateTransition:
    """纯 Python FSM 核心。给定当前 state + LLM 抽取结果，决定本轮要做什么。

    任何分支都可单测；每个 v1-v5 踩过的坑都对应一个 case。
    today 用于 exam_year 校验/默认（不传则取上海时区今天）。
    """
    today = today or today_shanghai()
    transition = StateTransition(intent=extraction.intent)
    committed: dict = {"sections": {}, "profile": {}}
    auto_filled: dict = {"sections": {}, "profile": {}}
    rejected: list[tuple[str, str]] = []

    # 1. 字段级校验（partial extraction）
    raw_fields = extraction.fields if isinstance(extraction.fields, dict) else {}

    # sections
    for item in raw_fields.get("sections") or []:
        pair = _section_pair(item)
        if pair is None:
            rejected.append(("section", "格式不对"))
            continue
        section, level = pair
        committed["sections"][section] = level

    # profile
    profile_raw = raw_fields.get("profile") if isinstance(raw_fields.get("profile"), dict) else raw_fields
    for fname in ("daily_minutes_weekday", "daily_minutes_weekend"):
        raw = profile_raw.get(fname) if isinstance(profile_raw, dict) else None
        if raw is None:
            continue
        ok, value = _validate_minutes(raw)
        if ok:
            committed["profile"][fname] = value
        else:
            rejected.append((fname, "一天 1-12 小时之间比较合理"))

    raw_year = profile_raw.get("exam_year") if isinstance(profile_raw, dict) else None
    if raw_year is not None:
        ok, value = _validate_year(raw_year, today=today)
        if ok:
            committed["profile"]["exam_year"] = value
        else:
            rejected.append(("exam_year", "近两三届里挑一年"))

    raw_mode = profile_raw.get("learning_mode") if isinstance(profile_raw, dict) else None
    if isinstance(raw_mode, str) and raw_mode in _VALID_MODES:
        committed["profile"]["learning_mode"] = raw_mode

    raw_primary = profile_raw.get("primary_subject") if isinstance(profile_raw, dict) else None
    primary_subject = normalize_section(raw_primary)
    if primary_subject is not None:
        committed["profile"]["primary_subject"] = primary_subject

    # 2. 处理 LLM 给的 rejected_field_names（双保险，LLM 可能也会标）
    for fname in extraction.rejected_field_names or []:
        if isinstance(fname, str) and fname.strip():
            if not any(name == fname for name, _ in rejected):
                rejected.append((fname, _hint_for_field(fname)))

    # 3. 处理意图
    intent = (extraction.intent or "").strip()
    flags = set(extraction.ambiguity_flags or [])
    reasons: list[str] = []

    if intent == "skip_to_plan":
        fill = _compute_stop_signal_defaults(state, committed, auto_filled, today=today)
        _merge_fill(auto_filled, fill)
        if fill.get("sections") or fill.get("profile"):
            reasons.append("stop_signal_with_missing")
        if "learning_mode" in (fill.get("profile") or {}):
            reasons.append("upgrade_from_default")
        transition.next_stage = OnboardingStage.DONE_PLAN

    elif intent == "start_diagnostic":
        fill = _compute_stop_signal_defaults(state, committed, auto_filled, today=today)
        _merge_fill(auto_filled, fill)
        if fill.get("sections") or fill.get("profile"):
            reasons.append("stop_signal_with_missing")
        if "learning_mode" in (fill.get("profile") or {}):
            reasons.append("upgrade_from_default")
        transition.next_stage = OnboardingStage.DONE_DIAGNOSTIC

    elif intent == "meta_question":
        transition.next_stage = OnboardingStage.FREEFORM_ESCAPE

    elif intent in {"abandon", "injection", "offtopic"}:
        transition.next_stage = state.current_stage  # stay

    else:
        # fill / clarify / confirm / reject_field / none
        # 3a. 处理 weekday/weekend 歧义
        if "weekday_weekend_combined" in flags:
            base = _coerce_int(profile_raw.get("daily_minutes_combined")) if isinstance(profile_raw, dict) else None
            # 没显式给 combined 时，沿用 default 兜底
            base_value = base if base and 60 <= base <= 720 else _default_minutes("daily_minutes_weekday")
            if state.daily_minutes_weekday is None and "daily_minutes_weekday" not in committed["profile"]:
                auto_filled["profile"]["daily_minutes_weekday"] = base_value
                reasons.append("ambiguous_input")
            if state.daily_minutes_weekend is None and "daily_minutes_weekend" not in committed["profile"]:
                auto_filled["profile"]["daily_minutes_weekend"] = base_value
                reasons.append("ambiguous_input")

        # 3b. vague_defer = 当前 stage 上的委托：只填当前 stage 该问的那一类字段。
        # 不再写 pending_propose 池——原"propose 池等下一轮 yes 再消费"路径无人消费，
        # 体感是 agent"短期失忆"；当前 stage 的委托直接兜底并继续推进。
        if "vague_defer" in flags:
            fill = _compute_vague_defer_fill(state, committed, auto_filled, today=today)
            _merge_fill(auto_filled, fill)
            if fill.get("sections") or fill.get("profile"):
                reasons.append("vague_defer_stage_scoped")
            if "learning_mode" in (fill.get("profile") or {}):
                reasons.append("upgrade_from_default")

        transition.next_stage = _compute_next_stage(state, committed, auto_filled)

    # 4. 计算 updates：本轮 committed 中的字段在 state 已有非空值且新值不同 → 记 (old, new)
    updates: dict[str, dict[str, tuple]] = {}
    for section, level in (committed.get("sections") or {}).items():
        prior = state.sections.get(section)
        if prior is not None and prior != level:
            updates.setdefault("sections", {})[section] = (prior, level)
    _PROFILE_FIELDS = (
        "daily_minutes_weekday",
        "daily_minutes_weekend",
        "learning_mode",
        "primary_subject",
        "exam_year",
    )
    for fname in _PROFILE_FIELDS:
        if fname not in (committed.get("profile") or {}):
            continue
        new_value = committed["profile"][fname]
        prior = getattr(state, fname, None)
        if prior is not None and prior != new_value:
            updates.setdefault("profile", {})[fname] = (prior, new_value)

    # 5. 清理：committed 里若有 sections / profile 都为空，清掉
    if not committed["sections"]:
        committed.pop("sections")
    if not committed["profile"]:
        committed.pop("profile")
    if not auto_filled["sections"]:
        auto_filled.pop("sections")
    if not auto_filled["profile"]:
        auto_filled.pop("profile")

    # 5. 计算 recurring_rejected：本轮 rejected 字段名 ∩ state 上轮 reject 列表
    prior_rejected = set(state.recently_rejected_fields or [])
    rejected_names_this_turn = {fname for fname, _ in rejected}
    recurring = sorted(rejected_names_this_turn & prior_rejected)

    transition.committed = committed
    transition.auto_filled = auto_filled
    transition.rejected = rejected
    transition.auto_filled_reasons = reasons
    transition.updates = updates
    transition.recurring_rejected = recurring
    return transition


def _hint_for_field(field_name: str) -> str:
    if field_name in ("daily_minutes_weekday", "daily_minutes_weekend"):
        return "一天 1-12 小时之间比较合理"
    if field_name == "exam_year":
        return "近两三届里挑一年"
    if field_name == "learning_mode":
        return "节奏需要在'一门一门攻'和'几门同时推进'里挑一个"
    return "格式不对"


# ---------- 工具：把 transition 数据展开供持久化使用 ----------


def merged_section_updates(transition: StateTransition) -> dict[str, str]:
    """供 apply_partial_self_assessment 用。"""
    out: dict[str, str] = {}
    out.update(transition.committed.get("sections") or {})
    out.update(transition.auto_filled.get("sections") or {})
    return out


def merged_profile_updates(transition: StateTransition) -> dict[str, Any]:
    """供 _upsert_user_profile 用。"""
    out: dict[str, Any] = {}
    out.update(transition.committed.get("profile") or {})
    out.update(transition.auto_filled.get("profile") or {})
    return out


def auto_filled_field_names(transition: StateTransition) -> list[str]:
    """转成扁平 audit list（供 onboarding_meta 持久化）。"""
    names: list[str] = []
    for sec in (transition.auto_filled.get("sections") or {}):
        names.append(f"section.{sec}")
    for fname in (transition.auto_filled.get("profile") or {}):
        names.append(fname)
    return names
