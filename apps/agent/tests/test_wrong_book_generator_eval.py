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


def test_wrong_book_patch_carries_synchronized_origin() -> None:
    generator = WrongBookGenerator()

    base_card = generator.generate_card(
        WrongBookInput(due_today_count=0, total_open_count=1)
    )
    assert base_card["origin"]["label"] == "错题本"
    assert base_card["origin"]["type"] == "analytical"

    patch_many_due = generator.generate_patch(
        WrongBookInput(due_today_count=7, total_open_count=7),
        current_card=base_card,
    )
    assert "origin" in patch_many_due
    assert patch_many_due["origin"]["type"] == "analytical"
    assert "7" in patch_many_due["origin"]["label"]

    patch_few_due = generator.generate_patch(
        WrongBookInput(
            due_today_count=2,
            total_open_count=7,
            due_item_ids=["42", "43"],
        ),
        current_card=base_card,
    )
    assert patch_few_due["origin"]["type"] == "multi"
    ref_ids = [ref["ref_id"] for ref in patch_few_due["origin"]["refs"]]
    assert ref_ids == ["42", "43"]


def test_wrong_book_patch_origin_passes_guard_and_merges() -> None:
    from app.services.thread_events import merge_card_patch

    generator = WrongBookGenerator()
    base_card = generator.generate_card(
        WrongBookInput(due_today_count=0, total_open_count=1)
    )
    patch = generator.generate_patch(
        WrongBookInput(
            due_today_count=5,
            total_open_count=9,
            due_item_ids=["100", "101", "102", "103", "104"],
        ),
        current_card=base_card,
    )
    merged = merge_card_patch(base_card, patch)
    validate_card_part(merged)
    assert merged["origin"]["type"] == "analytical"
    assert "5" in merged["origin"]["label"]
