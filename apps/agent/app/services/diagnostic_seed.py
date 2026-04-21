from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Question


SEED_PATH = Path(__file__).resolve().parents[1] / "data" / "diagnostic_seed_408.json"


class DiagnosticSeedError(RuntimeError):
    pass


@dataclass(frozen=True)
class DiagnosticSeedItem:
    sequence_number: int
    section: str
    difficulty: str
    question_uid: str


def load_diagnostic_seed() -> list[DiagnosticSeedItem]:
    raw = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    questions = raw.get("questions")
    if not isinstance(questions, list) or len(questions) != 8:
        raise DiagnosticSeedError("diagnostic_seed_408.json must contain exactly 8 questions")

    items = [
        DiagnosticSeedItem(
            sequence_number=int(item["sequence_number"]),
            section=str(item["section"]).upper(),
            difficulty=str(item.get("difficulty") or "medium"),
            question_uid=str(item["question_uid"]),
        )
        for item in questions
    ]
    if sorted(item.sequence_number for item in items) != list(range(1, 9)):
        raise DiagnosticSeedError("diagnostic seed sequence_number must be 1..8")
    if {item.section for item in items} != {"DS", "CO", "OS", "CN"}:
        raise DiagnosticSeedError("diagnostic seed must cover DS, CO, OS, CN")
    return sorted(items, key=lambda item: item.sequence_number)


def load_seed_questions(db: Session) -> list[tuple[DiagnosticSeedItem, Question]]:
    items = load_diagnostic_seed()
    question_uids = [item.question_uid for item in items]
    rows = db.scalars(select(Question).where(Question.question_uid.in_(question_uids))).all()
    by_uid = {row.question_uid: row for row in rows}

    missing = [uid for uid in question_uids if uid not in by_uid]
    if missing:
        raise DiagnosticSeedError(f"diagnostic seed question_uid missing: {', '.join(missing)}")

    invalid = [row.question_uid for row in rows if row.answer_type != "single_choice"]
    if invalid:
        raise DiagnosticSeedError(f"diagnostic seed requires answer_type='single_choice': {', '.join(invalid)}")

    return [(item, by_uid[item.question_uid]) for item in items]


def validate_diagnostic_seed(db: Session) -> None:
    load_seed_questions(db)
