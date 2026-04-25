from __future__ import annotations

from typing import Literal, TypedDict


PlanPhase = Literal["foundation", "intensive", "sprint"]
TaskType = Literal["lecture", "practice", "review", "mock_exam", "diagnostic"]


class TaskRatios(TypedDict):
    lecture: float
    practice: float
    review: float
    mock_exam: float
    diagnostic: float


PHASE_LABELS: dict[PlanPhase, str] = {
    "foundation": "基础期",
    "intensive": "强化期",
    "sprint": "冲刺期",
}

PHASE_RATIO_TABLE: dict[PlanPhase, TaskRatios] = {
    "foundation": {
        "lecture": 0.60,
        "practice": 0.30,
        "review": 0.10,
        "mock_exam": 0.0,
        "diagnostic": 0.0,
    },
    "intensive": {
        "lecture": 0.20,
        "practice": 0.50,
        "review": 0.25,
        "mock_exam": 0.05,
        "diagnostic": 0.0,
    },
    "sprint": {
        "lecture": 0.10,
        "practice": 0.20,
        "review": 0.50,
        "mock_exam": 0.20,
        "diagnostic": 0.0,
    },
}

COLD_START_FOUNDATION_RATIOS: TaskRatios = {
    "lecture": 0.70,
    "practice": 0.30,
    "review": 0.0,
    "mock_exam": 0.0,
    "diagnostic": 0.0,
}


def phase_for_days_until_exam(days: int) -> PlanPhase:
    if days > 180:
        return "foundation"
    if days >= 60:
        return "intensive"
    return "sprint"


def is_foundation_cold_start(*, phase: PlanPhase, days_since_plan_start: int | None) -> bool:
    if phase != "foundation" or days_since_plan_start is None:
        return False
    return 0 <= days_since_plan_start < 14


def task_ratios_for_phase(
    phase: PlanPhase,
    *,
    days_since_plan_start: int | None = None,
) -> TaskRatios:
    if is_foundation_cold_start(phase=phase, days_since_plan_start=days_since_plan_start):
        return COLD_START_FOUNDATION_RATIOS.copy()
    return PHASE_RATIO_TABLE[phase].copy()
