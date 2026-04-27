"""Onboarding 内部提示枚举与基础常量。

stage 只用于描述当前 picture 的缺口，不再驱动回复分支或提交决策。
"""

from __future__ import annotations

from enum import Enum
from typing import Final


class OnboardingStage(str, Enum):
    """根据已知字段派生出的缺口标签。"""

    WELCOME = "welcome"
    COLLECT_SECTIONS = "collect_sections"
    COLLECT_TIME = "collect_time"
    COLLECT_MODE = "collect_mode"
    COLLECT_YEAR = "collect_year"
    READY = "ready"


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
