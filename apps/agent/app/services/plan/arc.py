from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Literal

from app.core.config import AGENT_ROOT
from app.services.plan.phases import PlanPhase, phase_for_days_until_exam


LearningMode = Literal["sequential", "parallel"]
logger = logging.getLogger(__name__)
_EXAM_DATES_PATH = AGENT_ROOT / "app" / "data" / "exam_dates_408.json"


@dataclass(frozen=True)
class WeekWindow:
    requested_date: date
    valid_from: date
    valid_to: date
    week_start: date
    week_end: date
    days_remaining: int
    skipped_current_week: bool
    dynamic_min_tasks: int


@dataclass(frozen=True)
class ExamArc:
    exam_year: int
    exam_date: date
    today: date
    days_until_exam: int
    phase: PlanPhase
    week_window: WeekWindow
    default_learning_mode: LearningMode


@lru_cache(maxsize=1)
def _load_exam_dates(path: Path = _EXAM_DATES_PATH) -> dict[int, date]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {int(item["year"]): date.fromisoformat(str(item["date"])) for item in raw}


def _third_sunday(year: int) -> date:
    current = date(year, 12, 1)
    days_to_sunday = (6 - current.weekday()) % 7
    first_sunday = current + timedelta(days=days_to_sunday)
    return first_sunday + timedelta(days=14)


def get_exam_date(year: int) -> date:
    exam_dates = _load_exam_dates()
    if year in exam_dates:
        return exam_dates[year]
    fallback = _third_sunday(year)
    logger.warning("exam date for %s missing; fallback to %s", year, fallback.isoformat())
    return fallback


def days_until_exam(*, today: date, exam_date: date) -> int:
    return (exam_date - today).days


def default_learning_mode_for_phase(phase: PlanPhase) -> LearningMode:
    return "sequential" if phase == "foundation" else "parallel"


def natural_week_window(today: date, *, is_first_plan: bool = True) -> WeekWindow:
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    days_remaining = (week_end - today).days + 1
    if is_first_plan and days_remaining <= 3:
        next_week_start = week_start + timedelta(days=7)
        next_week_end = next_week_start + timedelta(days=6)
        return WeekWindow(
            requested_date=today,
            valid_from=next_week_start,
            valid_to=next_week_end,
            week_start=next_week_start,
            week_end=next_week_end,
            days_remaining=7,
            skipped_current_week=True,
            dynamic_min_tasks=7,
        )
    return WeekWindow(
        requested_date=today,
        valid_from=today if is_first_plan else week_start,
        valid_to=week_end,
        week_start=week_start,
        week_end=week_end,
        days_remaining=days_remaining,
        skipped_current_week=False,
        dynamic_min_tasks=days_remaining if is_first_plan else 7,
    )


def current_exam_arc(*, today: date, exam_year: int, is_first_plan: bool = True) -> ExamArc:
    exam_date = get_exam_date(exam_year)
    remaining = days_until_exam(today=today, exam_date=exam_date)
    phase = phase_for_days_until_exam(remaining)
    return ExamArc(
        exam_year=exam_year,
        exam_date=exam_date,
        today=today,
        days_until_exam=remaining,
        phase=phase,
        week_window=natural_week_window(today, is_first_plan=is_first_plan),
        default_learning_mode=default_learning_mode_for_phase(phase),
    )
