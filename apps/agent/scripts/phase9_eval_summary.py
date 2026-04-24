from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


AGENT_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = AGENT_ROOT.parents[1]
GOLDEN_ROOT = AGENT_ROOT / "tests" / "golden"

GENERATOR_FILES = {
    "plan": "plan_generator_cases.json",
    "question": "question_generator_cases.json",
    "summary": "summary_generator_cases.json",
    "explanation": "explanation_generator_cases.json",
    "wrong_book": "wrong_book_generator_cases.json",
    "retrospective": "retrospective_generator_cases.json",
    "self_assessment": "self_assessment_generator_cases.json",
}

SCORE_KEYS = ("tone_consistency", "buffer_compliance", "factual_correctness")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve_output(path_text: str | None) -> Path | None:
    if not path_text:
        return None
    path = Path(path_text)
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path


def generator_summary() -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    total_cases = 0
    for name, filename in GENERATOR_FILES.items():
        path = GOLDEN_ROOT / filename
        cases = _load_json(path)
        case_count = len(cases) if isinstance(cases, list) else 0
        total_cases += case_count
        files.append(
            {
                "name": name,
                "path": str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
                "case_count": case_count,
                "per_generator_min_met": case_count >= 10,
            }
        )
    return {
        "case_count": total_cases,
        "phase9_target_cases": 350,
        "phase9_target_met": total_cases >= 350,
        "pass_rate_threshold": 0.85,
        "files": files,
    }


def dialogue_summary() -> dict[str, Any]:
    root = GOLDEN_ROOT / "dialogue"
    case_paths = sorted(path for path in root.glob("*/*.json") if not path.name.endswith(".score.json"))
    score_rows: list[dict[str, Any]] = []
    missing_scores: list[str] = []
    personas: dict[str, int] = {}

    for case_path in case_paths:
        case = _load_json(case_path)
        persona = str(case.get("persona") or "")
        personas[persona] = personas.get(persona, 0) + 1
        score_path = case_path.with_name(case_path.stem + ".score.json")
        if not score_path.exists():
            missing_scores.append(str(score_path.relative_to(REPO_ROOT)).replace("\\", "/"))
            continue
        score = _load_json(score_path)
        scores = score.get("scores") if isinstance(score.get("scores"), dict) else {}
        score_rows.append({key: int(scores.get(key) or 0) for key in SCORE_KEYS})

    averages: dict[str, float] = {}
    minimum = None
    for key in SCORE_KEYS:
        values = [row[key] for row in score_rows if row.get(key)]
        if values:
            averages[key] = round(sum(values) / len(values), 2)
            key_min = min(values)
            minimum = key_min if minimum is None else min(minimum, key_min)

    return {
        "case_count": len(case_paths),
        "personas": dict(sorted(personas.items())),
        "score_files": len(score_rows),
        "missing_score_files": missing_scores,
        "average_scores": averages,
        "minimum_score": minimum,
        "self_review_threshold": 4,
        "self_review_threshold_met": bool(minimum is not None and minimum >= 4),
    }


def build_report() -> dict[str, Any]:
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "generator_eval": generator_summary(),
        "dialogue_eval": dialogue_summary(),
        "commands": {
            "generator_eval": (
                "python -m pytest -q tests/test_plan_generator_eval.py "
                "tests/test_question_generator_eval.py tests/test_summary_generator_eval.py "
                "tests/test_explanation_generator_eval.py tests/test_wrong_book_generator_eval.py "
                "tests/test_retrospective_generator_eval.py tests/test_self_assessment_generator_eval.py"
            ),
            "dialogue_eval": "python -m pytest -q -o addopts= -m dialogue_eval tests/test_phase6_dialogue_eval.py",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize Phase 9 Agent eval coverage.")
    parser.add_argument("--output", help="Optional JSON report path, relative to repo root.")
    args = parser.parse_args()

    report = build_report()
    text = json.dumps(report, ensure_ascii=False, indent=2)
    output = _resolve_output(args.output)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
