"""加载 onboarding/prompts/*.md。"""

from __future__ import annotations

from pathlib import Path

PROMPT_ROOT = Path(__file__).resolve().parent / "prompts"


def load_prompt(name: str) -> tuple[dict[str, str], str]:
    raw = (PROMPT_ROOT / name).read_text(encoding="utf-8")
    if not raw.startswith("---"):
        return {}, raw

    _, frontmatter, body = raw.split("---", 2)
    meta: dict[str, str] = {}
    for line in frontmatter.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip("'\"")
    return meta, body.strip()
