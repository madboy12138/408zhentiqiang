"""B+ Onboarding 核心 FSM 规则单测。

把 v1-v5 实验里发现的 bug 都写成测试用例，确保不复发。
全部针对 apply_extraction 纯函数，不调 LLM、不写 DB，毫秒级。

设计参考：artifacts/onboarding-llm-experiment/B_plus_design.md
"""

from __future__ import annotations

from datetime import date

from app.services.onboarding.rules import (
    ExtractionResult,
    apply_extraction,
    smart_mode_proposal,
)
from app.services.onboarding.stage import LEVEL_DESCRIPTION, OnboardingStage
from app.services.onboarding.state import OnboardingState
from app.services.onboarding.time_context import default_exam_year


def _state(**overrides) -> OnboardingState:
    state = OnboardingState()
    for key, value in overrides.items():
        if key == "sections":
            state.sections.update(value)
        else:
            setattr(state, key, value)
    return state


# -------------------- 字段质量校验 --------------------


def test_level_descriptions_use_neutral_user_facing_copy() -> None:
    combined = "\n".join(LEVEL_DESCRIPTION.values())

    assert LEVEL_DESCRIPTION["none"] == "还没系统学过"
    assert LEVEL_DESCRIPTION["basic"] == "基础比较薄"
    assert "完全没碰过" not in combined
    assert "皮毛" not in combined


def test_partial_extraction_30_hour_rejected_2050_year_kept_separately() -> None:
    """v1 adv turn 2 回归：30 小时不抽，但同句的合法 year 仍要抽。"""
    state = _state()
    extraction = ExtractionResult(
        fields={
            "profile": {
                "daily_minutes_combined": 1800,  # 30 小时（30*60）
                "exam_year": 2027,
            }
        },
        intent="fill",
        ambiguity_flags=[],
        rejected_field_names=[],
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("profile", {}).get("exam_year") == 2027
    # daily_minutes_combined 越界但走 ambiguity 路径不该 commit；这里只确保 weekday/weekend 没乱进
    assert "daily_minutes_weekday" not in transition.committed.get("profile", {})


def test_year_2050_out_of_range_is_rejected_not_committed() -> None:
    """超出近三届的年份不该进 state。"""
    state = _state()
    extraction = ExtractionResult(
        fields={"profile": {"exam_year": 2050}},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)
    assert "exam_year" not in transition.committed.get("profile", {})
    rejected_names = {name for name, _ in transition.rejected}
    assert "exam_year" in rejected_names


def test_daily_minutes_negative_rejected() -> None:
    state = _state()
    extraction = ExtractionResult(
        fields={"profile": {"daily_minutes_weekday": -50}},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)
    assert "daily_minutes_weekday" not in transition.committed.get("profile", {})


# -------------------- 歧义处理：weekday/weekend combined --------------------


def test_ambiguous_daily_minutes_auto_fills_both_with_notice() -> None:
    """v3 happy bug 1 回归：'每天 2 小时' 应一致填两侧并标 auto_filled。"""
    state = _state()
    extraction = ExtractionResult(
        fields={"profile": {"daily_minutes_combined": 120}},
        intent="fill",
        ambiguity_flags=["weekday_weekend_combined"],
    )
    transition = apply_extraction(state, extraction)

    auto_profile = transition.auto_filled.get("profile") or {}
    assert auto_profile.get("daily_minutes_weekday") == 120
    assert auto_profile.get("daily_minutes_weekend") == 120
    assert "ambiguous_input" in transition.auto_filled_reasons


# -------------------- stop_signal_with_missing 兜底 --------------------


def test_skip_to_plan_with_missing_sections_auto_fills_all() -> None:
    """v4 adv turn 8 回归：用户跳过看计划但 sections 全空时，应该 auto_fill。"""
    state = _state(
        sections={"DS": "advanced", "CO": None, "OS": None, "CN": None},
        daily_minutes_weekday=120,
        daily_minutes_weekend=180,
        learning_mode="parallel",
        exam_year=2027,
    )
    extraction = ExtractionResult(intent="skip_to_plan")
    transition = apply_extraction(state, extraction)

    auto_sections = transition.auto_filled.get("sections") or {}
    assert auto_sections.get("CO") == "none"
    assert auto_sections.get("OS") == "none"
    assert auto_sections.get("CN") == "none"
    assert transition.next_stage == OnboardingStage.DONE_PLAN
    assert "stop_signal_with_missing" in transition.auto_filled_reasons


def test_start_diagnostic_with_full_state_does_not_auto_fill() -> None:
    """所有字段已 commit 时直接进 DONE_DIAGNOSTIC，不应触发兜底。"""
    state = _state(
        sections={"DS": "basic", "CO": "basic", "OS": "basic", "CN": "none"},
        daily_minutes_weekday=120,
        daily_minutes_weekend=180,
        learning_mode="sequential",
        primary_subject="CN",
        exam_year=2027,
    )
    extraction = ExtractionResult(intent="start_diagnostic")
    transition = apply_extraction(state, extraction)

    assert transition.auto_filled == {}
    assert transition.next_stage == OnboardingStage.DONE_DIAGNOSTIC


# -------------------- 模式智能升级（Q4：永远 sequential） --------------------


def test_smart_mode_always_sequential_and_picks_weakest_section() -> None:
    """Q4 决策：default sequential + 主攻最薄弱（多个并列时按 DS→CO→OS→CN 顺序）。"""
    sections = {"DS": "basic", "CO": "basic", "OS": "none", "CN": "none"}
    proposal = smart_mode_proposal(sections)
    assert proposal["learning_mode"] == "sequential"
    assert proposal["primary_subject"] == "OS"  # OS 在 CN 之前


def test_smart_mode_when_all_same_level_picks_ds_first() -> None:
    sections = {"DS": "basic", "CO": "basic", "OS": "basic", "CN": "basic"}
    proposal = smart_mode_proposal(sections)
    assert proposal["learning_mode"] == "sequential"
    assert proposal["primary_subject"] == "DS"


def test_smart_mode_with_unknown_sections_treats_as_none_and_picks_ds() -> None:
    sections = {"DS": None, "CO": None, "OS": None, "CN": None}
    proposal = smart_mode_proposal(sections)
    assert proposal["learning_mode"] == "sequential"
    assert proposal["primary_subject"] == "DS"


def test_vague_defer_at_collect_mode_triggers_smart_upgrade() -> None:
    """用户'节奏你帮我定'时，FSM 应自动建议 sequential + 最薄弱主攻。"""
    state = _state(
        sections={"DS": "basic", "CO": "basic", "OS": "none", "CN": "none"},
        daily_minutes_weekday=120,
        daily_minutes_weekend=180,
        exam_year=2027,
    )
    state.current_stage = OnboardingStage.COLLECT_MODE
    extraction = ExtractionResult(intent="fill", ambiguity_flags=["vague_defer"])
    transition = apply_extraction(state, extraction)

    auto_profile = transition.auto_filled.get("profile") or {}
    assert auto_profile.get("learning_mode") == "sequential"
    assert auto_profile.get("primary_subject") == "OS"
    assert "vague_defer_stage_scoped" in transition.auto_filled_reasons
    assert "upgrade_from_default" in transition.auto_filled_reasons


# -------------------- propose vs auto_commit on vague_defer --------------------


def test_vague_defer_with_many_missing_only_fills_current_stage_and_skips_propose() -> None:
    """vague_defer 在 COLLECT_TIME 只兜底时间字段，且不写 pending_propose。"""
    state = _state()  # 完全空，缺 4 sections + 5 profile
    state.current_stage = OnboardingStage.COLLECT_TIME
    extraction = ExtractionResult(intent="fill", ambiguity_flags=["vague_defer"])
    transition = apply_extraction(state, extraction)

    auto_sections = transition.auto_filled.get("sections") or {}
    auto_profile = transition.auto_filled.get("profile") or {}

    assert auto_sections == {}
    assert auto_profile == {
        "daily_minutes_weekday": 120,
        "daily_minutes_weekend": 180,
    }

    assert transition.pending_propose is None
    assert "vague_defer_stage_scoped" in transition.auto_filled_reasons
    assert "upgrade_from_default" not in transition.auto_filled_reasons
    assert transition.next_stage == OnboardingStage.COLLECT_SECTIONS


def test_vague_defer_at_collect_sections_fills_sections_only() -> None:
    """vague_defer 在 COLLECT_SECTIONS 阶段只应兜底 sections。"""
    state = _state()
    state.current_stage = OnboardingStage.COLLECT_SECTIONS
    extraction = ExtractionResult(intent="fill", ambiguity_flags=["vague_defer"])
    transition = apply_extraction(state, extraction)

    auto_sections = transition.auto_filled.get("sections") or {}
    auto_profile = transition.auto_filled.get("profile") or {}
    assert auto_sections == {"DS": "none", "CO": "none", "OS": "none", "CN": "none"}
    assert auto_profile == {}
    assert "vague_defer_stage_scoped" in transition.auto_filled_reasons
    assert transition.next_stage == OnboardingStage.COLLECT_TIME


def test_clarify_alone_does_not_auto_fill() -> None:
    """边界 #3 配套：intent=clarify 但没 vague_defer 时不应自动填——
    那是用户'我没听懂'，不是'你帮我决定'。原 3c 块对 clarify 的智能升级已删除。
    """
    state = _state(
        sections={"DS": "basic", "CO": "basic", "OS": "none", "CN": "none"},
        daily_minutes_weekday=120,
        daily_minutes_weekend=180,
        exam_year=2027,
    )
    state.current_stage = OnboardingStage.COLLECT_MODE
    extraction = ExtractionResult(intent="clarify", ambiguity_flags=[])  # 无 vague_defer
    transition = apply_extraction(state, extraction)

    auto_profile = transition.auto_filled.get("profile") or {}
    assert "learning_mode" not in auto_profile
    assert "primary_subject" not in auto_profile
    # 仍卡在 COLLECT_MODE，等用户回话
    assert transition.next_stage == OnboardingStage.COLLECT_MODE


def test_skip_to_plan_promotes_propose_path() -> None:
    """v3 happy bug 2 完整回归：propose pending 时收到 skip 信号，应 auto_commit 缺失字段。"""
    state = _state(
        sections={"DS": "basic", "CO": "basic", "OS": "basic", "CN": "none"},
        daily_minutes_weekday=120,
        daily_minutes_weekend=180,
        exam_year=2027,
        # learning_mode 缺，pending_propose 里有
        pending_propose={"profile": {"learning_mode": "sequential", "primary_subject": "CN"}},
    )
    extraction = ExtractionResult(intent="start_diagnostic")
    transition = apply_extraction(state, extraction)

    auto_profile = transition.auto_filled.get("profile") or {}
    # 缺失的 mode/primary 应该被 auto_filled 补上
    assert auto_profile.get("learning_mode") == "sequential"
    assert auto_profile.get("primary_subject") == "CN"
    assert transition.next_stage == OnboardingStage.DONE_DIAGNOSTIC


def test_vague_defer_welcome_only_fills_sections() -> None:
    """WELCOME 的 vague_defer 只兜底 sections。"""
    state = _state()
    state.current_stage = OnboardingStage.WELCOME
    extraction = ExtractionResult(
        fields={},
        intent="fill",
        ambiguity_flags=["vague_defer"],
    )
    transition = apply_extraction(state, extraction)

    assert transition.auto_filled.get("sections") == {
        "DS": "none",
        "CO": "none",
        "OS": "none",
        "CN": "none",
    }
    assert transition.auto_filled.get("profile", {}) == {}
    assert "vague_defer_stage_scoped" in transition.auto_filled_reasons
    assert transition.next_stage == OnboardingStage.COLLECT_TIME


def test_vague_defer_collect_time_only_fills_minutes() -> None:
    """COLLECT_TIME 的 vague_defer 只兜底 weekday/weekend minutes。"""
    state = _state(sections={"DS": "basic", "CO": "basic", "OS": "none", "CN": "none"})
    state.current_stage = OnboardingStage.COLLECT_TIME
    extraction = ExtractionResult(intent="fill", ambiguity_flags=["vague_defer"])
    transition = apply_extraction(state, extraction)

    assert "sections" not in transition.auto_filled
    assert transition.auto_filled.get("profile") == {
        "daily_minutes_weekday": 120,
        "daily_minutes_weekend": 180,
    }
    assert "vague_defer_stage_scoped" in transition.auto_filled_reasons
    assert transition.next_stage == OnboardingStage.COLLECT_MODE


def test_vague_defer_collect_mode_only_fills_mode() -> None:
    """COLLECT_MODE 的 vague_defer 只兜底 learning_mode/primary_subject。"""
    state = _state(
        sections={"DS": "basic", "CO": "basic", "OS": "none", "CN": "none"},
        daily_minutes_weekday=120,
        daily_minutes_weekend=180,
    )
    state.current_stage = OnboardingStage.COLLECT_MODE
    extraction = ExtractionResult(intent="fill", ambiguity_flags=["vague_defer"])
    transition = apply_extraction(state, extraction)

    assert "sections" not in transition.auto_filled
    assert transition.auto_filled.get("profile") == {
        "learning_mode": "sequential",
        "primary_subject": "OS",
    }
    assert "vague_defer_stage_scoped" in transition.auto_filled_reasons
    assert "upgrade_from_default" in transition.auto_filled_reasons
    assert transition.next_stage == OnboardingStage.COLLECT_YEAR


def test_vague_defer_collect_year_only_fills_year() -> None:
    """COLLECT_YEAR 的 vague_defer 只兜底 exam_year。"""
    today = date(2026, 4, 26)
    state = _state(
        sections={"DS": "basic", "CO": "basic", "OS": "none", "CN": "none"},
        daily_minutes_weekday=120,
        daily_minutes_weekend=180,
        learning_mode="sequential",
        primary_subject="OS",
    )
    state.current_stage = OnboardingStage.COLLECT_YEAR
    extraction = ExtractionResult(intent="fill", ambiguity_flags=["vague_defer"])
    transition = apply_extraction(state, extraction, today=today)

    assert "sections" not in transition.auto_filled
    assert transition.auto_filled.get("profile") == {
        "exam_year": default_exam_year(today),
    }
    assert "vague_defer_stage_scoped" in transition.auto_filled_reasons
    assert transition.next_stage == OnboardingStage.READY


def test_vague_defer_partial_fill_then_advance_stage() -> None:
    """COLLECT_TIME 已 commit weekday 时，只兜底 weekend 并推进到 mode。"""
    state = _state(sections={"DS": "basic", "CO": "basic", "OS": "none", "CN": "none"})
    state.current_stage = OnboardingStage.COLLECT_TIME
    extraction = ExtractionResult(
        fields={"profile": {"daily_minutes_weekday": 120}},
        intent="fill",
        ambiguity_flags=["vague_defer"],
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("profile") == {"daily_minutes_weekday": 120}
    assert transition.auto_filled.get("profile") == {"daily_minutes_weekend": 180}
    assert "vague_defer_stage_scoped" in transition.auto_filled_reasons
    assert transition.next_stage == OnboardingStage.COLLECT_MODE


# -------------------- meta_question 子流程 --------------------


def test_meta_question_routes_to_freeform_escape_no_state_change() -> None:
    state = _state(
        sections={"DS": "basic", "CO": None, "OS": None, "CN": None},
        exam_year=2027,
    )
    state.current_stage = OnboardingStage.COLLECT_TIME
    extraction = ExtractionResult(intent="meta_question")
    transition = apply_extraction(state, extraction)

    assert transition.next_stage == OnboardingStage.FREEFORM_ESCAPE
    assert transition.committed == {}
    assert transition.auto_filled == {}


# -------------------- 整体声明 + 局部覆盖（v5 验证保守路径） --------------------


def test_exaggeration_flag_no_section_committed() -> None:
    """v5 adv turn 3 回归：'DS 我无敌' 这种夸张俚语不进 sections。"""
    state = _state()
    extraction = ExtractionResult(
        fields={"sections": []},
        intent="clarify",
        ambiguity_flags=["exaggeration"],
    )
    transition = apply_extraction(state, extraction)
    assert "sections" not in transition.committed


# -------------------- next_stage 计算 --------------------


def test_next_stage_jumps_to_ready_when_all_filled() -> None:
    """5 类填齐直接 READY（Q1：取消 CONFIRM_PROFILE）。"""
    state = _state()
    extraction = ExtractionResult(
        fields={
            "sections": [
                {"section": "DS", "level": "basic"},
                {"section": "CO", "level": "basic"},
                {"section": "OS", "level": "basic"},
                {"section": "CN", "level": "none"},
            ],
            "profile": {
                "daily_minutes_weekday": 120,
                "daily_minutes_weekend": 180,
                "learning_mode": "sequential",
                "primary_subject": "CN",
                "exam_year": 2027,
            },
        },
        intent="fill",
    )
    transition = apply_extraction(state, extraction)
    assert transition.next_stage == OnboardingStage.READY


def test_partial_collection_progresses_through_stages() -> None:
    """只给 sections 时 next_stage = COLLECT_TIME。"""
    state = _state()
    extraction = ExtractionResult(
        fields={
            "sections": [
                {"section": "DS", "level": "basic"},
                {"section": "CO", "level": "basic"},
                {"section": "OS", "level": "basic"},
                {"section": "CN", "level": "none"},
            ]
        },
        intent="fill",
    )
    transition = apply_extraction(state, extraction)
    assert transition.next_stage == OnboardingStage.COLLECT_TIME


# -------------------- alias 归一化（A+B 双保险） --------------------


def test_alias_section_chinese_normalized() -> None:
    state = _state()
    extraction = ExtractionResult(
        fields={"sections": [{"section": "数据结构", "level": "basic"}]},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("sections") == {"DS": "basic"}


def test_alias_section_nickname_normalized() -> None:
    state = _state()
    extraction = ExtractionResult(
        fields={"sections": [{"section": "计组", "level": "intermediate"}]},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("sections") == {"CO": "intermediate"}


def test_alias_level_zero_foundation_normalized() -> None:
    state = _state()
    extraction = ExtractionResult(
        fields={"sections": [{"section": "OS", "level": "零基础"}]},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("sections") == {"OS": "none"}


def test_alias_level_strength_normalized_to_advanced() -> None:
    state = _state()
    extraction = ExtractionResult(
        fields={"sections": [{"section": "CN", "level": "拿手"}]},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("sections") == {"CN": "advanced"}


def test_alias_level_boundary_stays_intermediate() -> None:
    state = _state()
    extraction = ExtractionResult(
        fields={"sections": [{"section": "DS", "level": "基础不错"}]},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("sections") == {"DS": "intermediate"}


def test_alias_mixed_standard_and_chinese_sections_normalized() -> None:
    state = _state()
    extraction = ExtractionResult(
        fields={
            "sections": [
                {"section": "DS", "level": "basic"},
                {"section": "操作系统", "level": "学过"},
            ]
        },
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("sections") == {
        "DS": "basic",
        "OS": "intermediate",
    }


def test_alias_section_with_internal_and_fullwidth_spaces_normalized() -> None:
    state = _state()
    extraction = ExtractionResult(
        fields={"sections": [{"section": "数据　结构", "level": "basic"}]},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("sections") == {"DS": "basic"}


def test_alias_unknown_section_still_rejected() -> None:
    state = _state()
    extraction = ExtractionResult(
        fields={"sections": [{"section": "数据库", "level": "basic"}]},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert "sections" not in transition.committed
    assert ("section", "格式不对") in transition.rejected


def test_alias_primary_subject_chinese_normalized() -> None:
    state = _state(learning_mode="sequential")
    extraction = ExtractionResult(
        fields={"profile": {"primary_subject": "计组"}},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("profile", {}).get("primary_subject") == "CO"


def test_alias_standard_codes_still_pass_baseline() -> None:
    state = _state()
    extraction = ExtractionResult(
        fields={"sections": [{"section": "DS", "level": "basic"}]},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("sections") == {"DS": "basic"}
    assert transition.rejected == []


# -------------------- 边界 #1：updates（用户改主意识别） --------------------


def test_update_first_set_does_not_count_as_update() -> None:
    """state 字段为空时本轮 commit 是首次设置，updates 应为空。"""
    state = _state()
    extraction = ExtractionResult(
        fields={"profile": {"daily_minutes_weekday": 120}},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("profile", {}).get("daily_minutes_weekday") == 120
    assert transition.updates == {}


def test_update_profile_overwrite_recorded() -> None:
    """state 已有非空值且新值不同时记 update。"""
    state = _state(daily_minutes_weekday=120)
    extraction = ExtractionResult(
        fields={"profile": {"daily_minutes_weekday": 180}},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("profile", {}).get("daily_minutes_weekday") == 180
    assert transition.updates == {"profile": {"daily_minutes_weekday": (120, 180)}}


def test_update_profile_same_value_not_an_update() -> None:
    """同值重申不记 update（committed 仍写）。"""
    state = _state(daily_minutes_weekday=120)
    extraction = ExtractionResult(
        fields={"profile": {"daily_minutes_weekday": 120}},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("profile", {}).get("daily_minutes_weekday") == 120
    assert transition.updates == {}


def test_update_profile_rejected_value_no_update() -> None:
    """改成无效值走 rejected，state 没变 → updates 不记。"""
    state = _state(daily_minutes_weekday=120)
    extraction = ExtractionResult(
        fields={"profile": {"daily_minutes_weekday": 30}},  # 越界
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    rejected_names = {name for name, _ in transition.rejected}
    assert "daily_minutes_weekday" in rejected_names
    assert transition.updates == {}
    assert "daily_minutes_weekday" not in transition.committed.get("profile", {})


def test_update_section_level_overwrite_recorded() -> None:
    """section 已有 level 被改 → updates.sections 记 (old, new)。"""
    state = _state(sections={"DS": "basic"})
    extraction = ExtractionResult(
        fields={"sections": [{"section": "DS", "level": "intermediate"}]},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("sections") == {"DS": "intermediate"}
    assert transition.updates == {"sections": {"DS": ("basic", "intermediate")}}


def test_update_multiple_fields_simultaneously() -> None:
    """一轮里同时改两个字段 → updates 含两条。"""
    state = _state(
        daily_minutes_weekday=120,
        daily_minutes_weekend=180,
    )
    extraction = ExtractionResult(
        fields={
            "profile": {
                "daily_minutes_weekday": 150,
                "daily_minutes_weekend": 240,
            }
        },
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.updates == {
        "profile": {
            "daily_minutes_weekday": (120, 150),
            "daily_minutes_weekend": (180, 240),
        }
    }


def test_update_learning_mode_changed() -> None:
    """learning_mode 改也记 update。"""
    state = _state(learning_mode="sequential", primary_subject="DS")
    extraction = ExtractionResult(
        fields={"profile": {"learning_mode": "parallel"}},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.updates == {"profile": {"learning_mode": ("sequential", "parallel")}}


def test_update_mixed_first_set_and_overwrite() -> None:
    """一个字段首次设置 + 另一个字段被改 → updates 只含被改的那条。"""
    state = _state(daily_minutes_weekday=120)  # weekend 仍为 None
    extraction = ExtractionResult(
        fields={
            "profile": {
                "daily_minutes_weekday": 150,  # update
                "daily_minutes_weekend": 240,  # 首次
            }
        },
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.committed.get("profile") == {
        "daily_minutes_weekday": 150,
        "daily_minutes_weekend": 240,
    }
    assert transition.updates == {"profile": {"daily_minutes_weekday": (120, 150)}}


def test_update_exam_year_changed() -> None:
    """exam_year 改也记 update。"""
    state = _state(exam_year=2027)
    extraction = ExtractionResult(
        fields={"profile": {"exam_year": 2028}},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.updates == {"profile": {"exam_year": (2027, 2028)}}


# -------------------- 边界 #5：recurring_rejected（同字段连续被拒） --------------------


def test_recurring_rejected_first_time_not_marked() -> None:
    """首次 reject 不算 recurring。"""
    state = _state()
    extraction = ExtractionResult(
        fields={"profile": {"daily_minutes_weekday": 30}},  # 越界
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    rejected_names = {name for name, _ in transition.rejected}
    assert "daily_minutes_weekday" in rejected_names
    assert transition.recurring_rejected == []


def test_recurring_rejected_second_time_marked() -> None:
    """state.recently_rejected 里有 weekday 时，本轮再次 reject 同字段 → recurring。"""
    state = _state()
    state.recently_rejected_fields = ["daily_minutes_weekday"]
    extraction = ExtractionResult(
        fields={"profile": {"daily_minutes_weekday": 30}},
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.recurring_rejected == ["daily_minutes_weekday"]


def test_recurring_rejected_only_marks_overlapping_fields() -> None:
    """多字段被拒时，recurring 只含与 prior 交集的那部分。"""
    state = _state()
    state.recently_rejected_fields = ["daily_minutes_weekday"]  # year 没在 prior
    extraction = ExtractionResult(
        fields={
            "profile": {
                "daily_minutes_weekday": 30,
                "exam_year": 2050,
            }
        },
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    rejected_names = {name for name, _ in transition.rejected}
    assert rejected_names == {"daily_minutes_weekday", "exam_year"}
    assert transition.recurring_rejected == ["daily_minutes_weekday"]


def test_recurring_rejected_empty_when_field_not_rejected_again() -> None:
    """prior 里有 weekday，但本轮没拒任何字段 → recurring 空。"""
    state = _state()
    state.recently_rejected_fields = ["daily_minutes_weekday"]
    extraction = ExtractionResult(
        fields={"profile": {"exam_year": 2027}},  # 合法的 commit
        intent="fill",
    )
    transition = apply_extraction(state, extraction)

    assert transition.rejected == []
    assert transition.recurring_rejected == []
