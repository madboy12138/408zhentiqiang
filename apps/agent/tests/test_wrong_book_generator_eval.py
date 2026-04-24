from __future__ import annotations

import json
from pathlib import Path

from app.generators.wrong_book import WrongBookGenerator, WrongBookInput
from app.orchestrator.nodes.guard import validate_card_part, validate_card_patch


GOLDEN_PATH = Path(__file__).resolve().parent / "golden" / "wrong_book_generator_cases.json"


def _load_cases() -> list[dict]:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


def _action_ids(card_or_patch: dict) -> list[str]:
    return [str(action.get("action_id")) for action in card_or_patch.get("actions") or []]


def _assert_expected(result: dict, expected: dict) -> bool:
    payload = result["payload"]
    if payload.get("system_fields") is not None:
        return False
    if result["state"] != expected["state"]:
        return False
    for key in ("due_today_count", "total_open_count", "recent_added_count"):
        if payload.get(key) != expected[key]:
            return False
    return _action_ids(result) == expected["action_ids"]


def _run_case(case: dict) -> bool:
    generator = WrongBookGenerator()
    data = WrongBookInput.model_validate(case["input"])
    if case["kind"] == "patch":
        base = generator.generate_card(WrongBookInput.model_validate(case["base"]))
        patch = generator.generate_patch(data, current_card=base)
        result = validate_card_patch(base, patch)
    else:
        result = generator.generate_card(data)
        validate_card_part(result)
    return _assert_expected(result, case["expect"])


def test_wrong_book_generator_golden_eval_pass_rate() -> None:
    cases = _load_cases()
    assert 10 <= len(cases) <= 15

    passed = sum(1 for case in cases if _run_case(case))
    pass_rate = passed / len(cases)

    assert pass_rate >= 0.85
