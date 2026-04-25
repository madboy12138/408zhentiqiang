from __future__ import annotations

from app.services.plan.phases import (
    COLD_START_FOUNDATION_RATIOS,
    PHASE_RATIO_TABLE,
    is_foundation_cold_start,
    phase_for_days_until_exam,
    task_ratios_for_phase,
)


def test_phase_boundaries_follow_days_until_exam() -> None:
    assert phase_for_days_until_exam(181) == "foundation"
    assert phase_for_days_until_exam(180) == "intensive"
    assert phase_for_days_until_exam(60) == "intensive"
    assert phase_for_days_until_exam(59) == "sprint"


def test_phase_ratio_table_matches_domain_rules() -> None:
    assert PHASE_RATIO_TABLE["foundation"] == {
        "lecture": 0.60,
        "practice": 0.30,
        "review": 0.10,
        "mock_exam": 0.0,
        "diagnostic": 0.0,
    }
    assert PHASE_RATIO_TABLE["intensive"]["practice"] == 0.50
    assert PHASE_RATIO_TABLE["sprint"]["mock_exam"] == 0.20


def test_foundation_cold_start_uses_review_zero_ratios_for_first_14_days() -> None:
    assert is_foundation_cold_start(phase="foundation", days_since_plan_start=0) is True
    assert is_foundation_cold_start(phase="foundation", days_since_plan_start=13) is True
    assert is_foundation_cold_start(phase="foundation", days_since_plan_start=14) is False
    assert task_ratios_for_phase("foundation", days_since_plan_start=13) == COLD_START_FOUNDATION_RATIOS


def test_non_foundation_never_uses_cold_start_ratios() -> None:
    assert is_foundation_cold_start(phase="intensive", days_since_plan_start=3) is False
    assert task_ratios_for_phase("intensive", days_since_plan_start=3) == PHASE_RATIO_TABLE["intensive"]
