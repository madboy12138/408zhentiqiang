from __future__ import annotations

import json
from pathlib import Path

from app.generators.summary import PracticeSummaryInput, ReviewSummaryInput, SummaryGenerator
from app.orchestrator.nodes.guard import validate_card_part


GOLDEN_PATH = Path(__file__).resolve().parent / "golden" / "summary_generator_cases.json"


def _load_cases() -> list[dict]:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


def _run_case(case: dict) -> bool:
    generator = SummaryGenerator()
    if case["kind"] == "practice":
        card = generator.generate_practice_card(PracticeSummaryInput.model_validate(case["input"]))
    else:
        card = generator.generate_review_card(ReviewSummaryInput.model_validate(case["input"]))

    validate_card_part(card)
    payload = card["payload"]
    expected = case["expect"]
    if payload["mode"] != expected["mode"]:
        return False
    if abs(float(payload["accuracy"]) - float(expected["accuracy"])) > 0.000001:
        return False
    if "wrong_book_added" in expected and payload.get("wrong_book_added") != expected["wrong_book_added"]:
        return False
    if "mastered_added" in expected and payload.get("mastered_added") != expected["mastered_added"]:
        return False
    if "system_fields" in payload:
        return False
    return True


def test_summary_generator_golden_eval_pass_rate() -> None:
    cases = _load_cases()
    assert 10 <= len(cases) <= 15

    passed = sum(1 for case in cases if _run_case(case))
    pass_rate = passed / len(cases)

    assert pass_rate >= 0.85
