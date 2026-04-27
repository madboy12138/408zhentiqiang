"""Onboarding FSM stage 枚举与基础常量。

设计：artifacts/onboarding-llm-experiment/B_plus_design.md §1
"""

from __future__ import annotations

from enum import Enum
from typing import Final


class OnboardingStage(str, Enum):
    """对话阶段。stage 不强制顺序，FSM 看 missing 字段自动跳。"""

    WELCOME = "welcome"
    COLLECT_SECTIONS = "collect_sections"
    COLLECT_TIME = "collect_time"
    COLLECT_MODE = "collect_mode"
    COLLECT_YEAR = "collect_year"
    READY = "ready"
    DONE_DIAGNOSTIC = "done_diagnostic"
    DONE_PLAN = "done_plan"
    FREEFORM_ESCAPE = "freeform_escape"


SECTION_ORDER: Final = ("DS", "CO", "OS", "CN")

LEVELS: Final = ("none", "basic", "intermediate", "advanced")

LEVEL_RANK: Final = {"none": 0, "basic": 1, "intermediate": 2, "advanced": 3}

# 用户面日常说法映射（reply prompt 引用）
LEVEL_DESCRIPTION: Final = {
    "none": "还没系统学过",
    "basic": "基础比较薄",
    "intermediate": "学过有印象",
    "advanced": "已经挺熟",
}

MODE_DESCRIPTION: Final = {
    "sequential": "一门一门攻",
    "parallel": "几门同时推进",
}


# 终态 set，用于判断是否结束 onboarding 主循环
TERMINAL_STAGES: Final = {OnboardingStage.DONE_DIAGNOSTIC, OnboardingStage.DONE_PLAN}
