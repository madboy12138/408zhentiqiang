"""Live API onboarding smoke test.

Skipped by default. Set ``LIVE_ONBOARDING=1`` to run against a live dev stack
(API on 8000, Agent on 8100, PostgreSQL up, OpenRouter key in agent .env).

Asserts the Y-plan dual-card layout (long_term + weekly) plus the plan range
covering the configured exam year. Persona defaults to ``xiaoli_2027``; override
via ``ONBOARDING_PROFILE``.
"""

from __future__ import annotations

import argparse
import os
from datetime import date
from pathlib import Path

import pytest

from onboarding_walkthrough import RUN_TIMEOUT_SECONDS, run


pytestmark = pytest.mark.skipif(
    os.environ.get("LIVE_ONBOARDING") != "1",
    reason="set LIVE_ONBOARDING=1 to run live API smoke against running dev stack",
)


def _walkthrough_args(profile: str) -> argparse.Namespace:
    return argparse.Namespace(
        profile=profile,
        api_base=os.environ.get("API_BASE", "http://127.0.0.1:8000/api/v1"),
        agent_base=os.environ.get("AGENT_BASE", "http://127.0.0.1:8100/api/v1"),
        account=os.environ.get("ONBOARDING_ACCOUNT", ""),
        password=os.environ.get("ONBOARDING_PASSWORD", "walkthrough123456"),
        timeout_seconds=int(os.environ.get("ONBOARDING_TIMEOUT", RUN_TIMEOUT_SECONDS)),
        max_turns=int(os.environ.get("ONBOARDING_MAX_TURNS", 18)),
        json_output="",
    )


def _persona_name() -> str:
    return os.environ.get("ONBOARDING_PROFILE", "xiaoli_2027")


def _exam_year_from_persona(profile_name: str) -> int | None:
    """Extract a 4-digit year from the persona ``all_facts`` for plan range check."""
    import json
    profile_path = Path(__file__).parent / "profiles" / f"{profile_name}.json"
    data = json.loads(profile_path.read_text(encoding="utf-8"))
    text = str(data.get("all_facts") or "")
    for token in text.split():
        digits = "".join(c for c in token if c.isdigit())
        if len(digits) == 4 and digits.startswith("20"):
            return int(digits)
    return None


def test_live_onboarding_yields_dual_plan_cards():
    profile = _persona_name()
    result = run(_walkthrough_args(profile))

    assert result["status"] == "PASS", result.get("error")
    assert result["adopted_plan_id"], "adopted_plan_id missing"
    assert result["weekly_plan_card_id"], "weekly plan_card not produced"
    assert result["long_term_plan_card_id"], "long_term plan_card not produced"

    cards_by_mode: dict[str, dict] = {}
    for card in result["cards"].values():
        if card.get("card_type") != "plan_card":
            continue
        payload = card.get("payload") or {}
        mode = payload.get("mode")
        if mode in {"weekly", "long_term"}:
            cards_by_mode[mode] = card

    assert set(cards_by_mode) == {"weekly", "long_term"}, list(cards_by_mode)

    weekly = cards_by_mode["weekly"]["payload"]
    assert weekly.get("error") is None
    assert weekly.get("tasks"), "weekly plan_card has no tasks"

    long_term = cards_by_mode["long_term"]["payload"]
    assert long_term.get("error") is None
    phases = long_term.get("phases") or []
    assert len(phases) == 3, f"long_term should have 3 phases, got {len(phases)}"
    phase_ids = [p.get("phase_id") for p in phases]
    assert phase_ids == ["foundation", "intensive", "sprint"], phase_ids

    exam_year = _exam_year_from_persona(profile)
    if exam_year is not None:
        valid_to = date.fromisoformat(long_term["valid_to"])
        assert valid_to.year == exam_year, (
            f"long_term valid_to year {valid_to.year} != persona exam_year {exam_year}"
        )
