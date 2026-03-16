from __future__ import annotations

from uuid import uuid4


def generate_question_uid() -> str:
    return f"q_{uuid4().hex}"
