from __future__ import annotations

from typing import Optional

from app.cards.self_assessment import SECTIONS
from app.services.onboarding.stage import LEVELS


SECTION_ALIASES: dict[str, str] = {
    "数据结构": "DS",
    "数据结构与算法": "DS",
    "数据结构基础": "DS",
    "数构": "DS",
    "ds": "DS",
    "计算机组成": "CO",
    "计算机组成原理": "CO",
    "计组": "CO",
    "组成原理": "CO",
    "co": "CO",
    "操作系统": "OS",
    "os": "OS",
    "计算机网络": "CN",
    "计网": "CN",
    "网络原理": "CN",
    "cn": "CN",
}

LEVEL_ALIASES: dict[str, str] = {
    "完全没碰": "none",
    "零基础": "none",
    "没碰过": "none",
    "完全不会": "none",
    "没学过": "none",
    "一窍不通": "none",
    "完全零基础": "none",
    "零": "none",
    "知道一点": "basic",
    "刚学": "basic",
    "皮毛": "basic",
    "入门": "basic",
    "略懂": "basic",
    "知道点皮毛": "basic",
    "刚开始看": "basic",
    "才学一点": "basic",
    "略懂一二": "basic",
    "弱": "basic",
    "较弱": "basic",
    "比较弱": "basic",
    "偏弱": "basic",
    "薄弱": "basic",
    "薄": "basic",
    "差": "basic",
    "比较差": "basic",
    "中等偏下": "basic",
    "中下": "basic",
    "偏下": "basic",
    "weak": "basic",
    "low": "basic",
    "beginner": "basic",
    "beginnerplus": "basic",
    "beginner_plus": "basic",
    "intermediate_low": "basic",
    "intermediatelow": "basic",
    "below_intermediate": "basic",
    "belowintermediate": "basic",
    "weakintermediate": "basic",
    "学过": "intermediate",
    "中等": "intermediate",
    "中等水平": "intermediate",
    "中等偏上": "intermediate",
    "中上": "intermediate",
    "偏上": "intermediate",
    "一般": "intermediate",
    "凑合": "intermediate",
    "马马虎虎": "intermediate",
    "有印象": "intermediate",
    "学过有印象": "intermediate",
    "学过但不稳": "intermediate",
    "还行": "intermediate",
    "稳": "intermediate",
    "相对稳": "intermediate",
    "基础不错": "intermediate",
    "已经挺熟": "advanced",
    "比较熟": "advanced",
    "熟练": "advanced",
    "拿手": "advanced",
    "很熟": "advanced",
    "学透了": "advanced",
    "刷过题": "advanced",
}


def _norm_key(s: str) -> str:
    return s.lower().replace(" ", "").replace("　", "")


_STANDARD_SECTION_CODES = {_norm_key(section): section for section in SECTIONS}
_STANDARD_LEVEL_CODES = {_norm_key(level): level for level in LEVELS}
_SECTION_ALIAS_MAP = {_norm_key(key): value for key, value in SECTION_ALIASES.items()}
_LEVEL_ALIAS_MAP = {_norm_key(key): value for key, value in LEVEL_ALIASES.items()}


def normalize_section(raw: object) -> Optional[str]:
    if raw is None:
        return None
    key = _norm_key(str(raw))
    if not key:
        return None
    if key in _STANDARD_SECTION_CODES:
        return _STANDARD_SECTION_CODES[key]
    return _SECTION_ALIAS_MAP.get(key)


def normalize_level(raw: object) -> Optional[str]:
    if raw is None:
        return None
    key = _norm_key(str(raw))
    if not key:
        return None
    if key in _STANDARD_LEVEL_CODES:
        return _STANDARD_LEVEL_CODES[key]
    return _LEVEL_ALIAS_MAP.get(key)
