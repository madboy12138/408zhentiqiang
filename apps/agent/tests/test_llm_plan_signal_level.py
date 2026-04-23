from __future__ import annotations

from app.services.llm_plan import _derive_signal_level


def test_signal_level_high_when_diagnostic_present() -> None:
    assert _derive_signal_level(has_full_self_assessment=True, has_diagnostic=True) == "high"
    assert _derive_signal_level(has_full_self_assessment=False, has_diagnostic=True) == "high"


def test_signal_level_medium_when_self_assessment_only() -> None:
    assert _derive_signal_level(has_full_self_assessment=True, has_diagnostic=False) == "medium"


def test_signal_level_low_when_no_signals() -> None:
    assert _derive_signal_level(has_full_self_assessment=False, has_diagnostic=False) == "low"
