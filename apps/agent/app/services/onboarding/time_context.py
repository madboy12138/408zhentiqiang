"""Onboarding 时间上下文：把"今天是哪天 / 距各候选考试还剩多久 / 哪些年份合理"
预计算成结构化 dict，注入三个 LLM 的 user payload，避免模型自己推算日期。

设计：所有 onboarding LLM 都不许自己推断"今年/明年"——必须读 time_context。
FSM 层（rules.py）也用 valid_exam_years / default_exam_year 替代硬编码 {2026,2027,2028}/2027。
"""

from __future__ import annotations

from datetime import date
from zoneinfo import ZoneInfo

from app.core.time import now_utc
from app.services.plan.arc import get_exam_date
from app.services.plan.phases import phase_for_days_until_exam


SHANGHAI = ZoneInfo("Asia/Shanghai")

_WEEKDAY_ZH = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")

# 候选考试年份从 today.year 开始扫到 today.year + N（含）。
# 408 一般只考虑当年/次年/再次年，三个就够。
_CANDIDATE_LOOKAHEAD_YEARS = 2

# 一个候选年份至少剩多少天才算"合理"（少于这个天数视作来不及，不建议作为 exam_year）。
_MIN_FEASIBLE_DAYS = 30

# default_exam_year 优先选 today.year + 1（沿用 B+ 设计），仅在它不合理时才回退。
_DEFAULT_TARGET_OFFSET = 1


def today_shanghai() -> date:
    return now_utc().astimezone(SHANGHAI).date()


def _candidate_years(today: date) -> list[int]:
    return [today.year + i for i in range(_CANDIDATE_LOOKAHEAD_YEARS + 1)]


def valid_exam_years(today: date | None = None) -> list[int]:
    today = today or today_shanghai()
    valid: list[int] = []
    for year in _candidate_years(today):
        if (get_exam_date(year) - today).days >= _MIN_FEASIBLE_DAYS:
            valid.append(year)
    return valid


def default_exam_year(today: date | None = None) -> int:
    today = today or today_shanghai()
    valid = valid_exam_years(today)
    target = today.year + _DEFAULT_TARGET_OFFSET
    if target in valid:
        return target
    if valid:
        return min(valid)
    return target


def build_time_context(today: date | None = None) -> dict:
    """返回供 LLM prompt 注入的结构化时间上下文。"""
    today = today or today_shanghai()
    valid = set(valid_exam_years(today))
    options: dict[str, dict] = {}
    for year in _candidate_years(today):
        exam_date = get_exam_date(year)
        days_left = (exam_date - today).days
        options[str(year)] = {
            "exam_date": exam_date.isoformat(),
            "days_until_exam": days_left,
            "weeks_until_exam": days_left // 7 if days_left >= 0 else days_left // 7,
            "phase": phase_for_days_until_exam(days_left),
            "feasible": year in valid,
        }
    return {
        "today": today.isoformat(),
        "current_year": today.year,
        "weekday_zh": _WEEKDAY_ZH[today.weekday()],
        "exam_year_options": options,
        "default_exam_year": default_exam_year(today),
    }
