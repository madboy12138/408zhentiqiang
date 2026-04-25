from __future__ import annotations

from datetime import date

from app.services.plan.arc import (
    current_exam_arc,
    days_until_exam,
    default_learning_mode_for_phase,
    get_exam_date,
    natural_week_window,
)


def test_get_exam_date_reads_408_date_table() -> None:
    assert get_exam_date(2026) == date(2026, 12, 19)
    assert get_exam_date(2030) == date(2030, 12, 21)


def test_get_exam_date_falls_back_to_third_sunday_for_missing_year() -> None:
    assert get_exam_date(2040) == date(2040, 12, 16)


def test_days_until_exam_is_plain_calendar_delta() -> None:
    assert days_until_exam(today=date(2026, 6, 22), exam_date=date(2026, 12, 19)) == 180


def test_default_learning_mode_comes_from_phase() -> None:
    assert default_learning_mode_for_phase("foundation") == "sequential"
    assert default_learning_mode_for_phase("intensive") == "parallel"
    assert default_learning_mode_for_phase("sprint") == "parallel"


def test_natural_week_window_generates_short_week_for_four_to_seven_days_remaining() -> None:
    window = natural_week_window(date(2026, 4, 22), is_first_plan=True)
    assert window.valid_from == date(2026, 4, 22)
    assert window.valid_to == date(2026, 4, 26)
    assert window.days_remaining == 5
    assert window.dynamic_min_tasks == 5
    assert window.skipped_current_week is False


def test_natural_week_window_skips_when_first_week_has_three_or_fewer_days() -> None:
    window = natural_week_window(date(2026, 4, 24), is_first_plan=True)
    assert window.valid_from == date(2026, 4, 27)
    assert window.valid_to == date(2026, 5, 3)
    assert window.days_remaining == 7
    assert window.dynamic_min_tasks == 7
    assert window.skipped_current_week is True


def test_current_exam_arc_combines_exam_date_phase_window_and_mode() -> None:
    arc = current_exam_arc(today=date(2026, 6, 22), exam_year=2026, is_first_plan=False)
    assert arc.exam_date == date(2026, 12, 19)
    assert arc.days_until_exam == 180
    assert arc.phase == "intensive"
    assert arc.default_learning_mode == "parallel"
    assert arc.week_window.valid_from == date(2026, 6, 22)
