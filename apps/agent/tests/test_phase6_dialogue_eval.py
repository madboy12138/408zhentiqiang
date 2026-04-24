from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import pytest


pytestmark = pytest.mark.dialogue_eval

GOLDEN_ROOT = Path(__file__).resolve().parent / "golden" / "dialogue"
PERSONAS = {"gentle", "sparring", "balanced"}
CATEGORIES = {"normal", "conflict", "abnormal"}
SCORE_KEYS = {"tone_consistency", "buffer_compliance", "factual_correctness"}


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _case_paths() -> list[Path]:
    return sorted(path for path in GOLDEN_ROOT.glob("*/*.json") if not path.name.endswith(".score.json"))


def test_dialogue_golden_set_has_required_persona_coverage():
    paths = _case_paths()
    by_persona: dict[str, list[dict]] = defaultdict(list)
    for path in paths:
        case = _load_json(path)
        by_persona[str(case["persona"])].append(case)

    assert set(by_persona) == PERSONAS
    for persona, cases in by_persona.items():
        assert len(cases) >= 5
        assert {case["category"] for case in cases} >= CATEGORIES
        assert all(case["input_context"]["user_context"]["user_profile"]["coach_persona"] == persona for case in cases)
        assert all(case["expected_tool"] in {"push_chat_message", "request_generate_card", "defer_request"} for case in cases)
        assert all(case["expected_behaviors"] for case in cases)
        assert all(case["forbidden_behaviors"] for case in cases)


def test_dialogue_score_files_use_five_point_three_axis_shape():
    for case_path in _case_paths():
        case = _load_json(case_path)
        score_path = case_path.with_name(case_path.stem + ".score.json")
        score = _load_json(score_path)

        assert score["case_id"] == case["id"]
        assert score["persona"] == case["persona"]
        assert score["model"] == "deepseek-v4-pro"
        assert set(score["scores"]) == SCORE_KEYS
        assert all(1 <= int(value) <= 5 for value in score["scores"].values())
        assert str(score.get("notes") or "").strip()
