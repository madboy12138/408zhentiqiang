from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

from app.core.config import AGENT_ROOT


class SyllabusPoint(TypedDict):
    point_id: str
    name: str
    subject: str
    chapter: str


SYLLABUS_PATH = Path(AGENT_ROOT) / "app" / "data" / "syllabus_408.json"
SUBJECTS = {"DS", "CO", "OS", "CN"}


@lru_cache(maxsize=1)
def load_syllabus() -> list[SyllabusPoint]:
    raw = json.loads(SYLLABUS_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("syllabus_408.json root must be a list")

    seen: set[str] = set()
    points: list[SyllabusPoint] = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("syllabus item must be an object")
        point_id = str(item.get("point_id") or "").strip()
        name = str(item.get("name") or "").strip()
        subject = str(item.get("subject") or "").strip().upper()
        chapter = str(item.get("chapter") or "").strip()
        if not point_id or not name or subject not in SUBJECTS or not chapter:
            raise ValueError(f"invalid syllabus item: {item!r}")
        if point_id in seen:
            raise ValueError(f"duplicated point_id: {point_id}")
        seen.add(point_id)
        points.append({"point_id": point_id, "name": name, "subject": subject, "chapter": chapter})

    if len(points) != 56:
        raise ValueError(f"syllabus_408.json must contain 56 points, got {len(points)}")
    if {point["subject"] for point in points} != SUBJECTS:
        raise ValueError("syllabus_408.json must cover DS/CO/OS/CN")
    return points


def reload_syllabus_for_test() -> None:
    load_syllabus.cache_clear()


def point_by_id(point_id: str) -> SyllabusPoint | None:
    normalized = str(point_id or "").strip()
    for point in load_syllabus():
        if point["point_id"] == normalized:
            return point
    return None


def valid_point_ids() -> set[str]:
    return {point["point_id"] for point in load_syllabus()}


def subject_of(point_id: str) -> str | None:
    point = point_by_id(point_id)
    return point["subject"] if point else None


def chapter_of(point_id: str) -> str | None:
    point = point_by_id(point_id)
    return point["chapter"] if point else None
