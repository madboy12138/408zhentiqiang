from __future__ import annotations

import json
from pathlib import Path

from app.core.config import AGENT_ROOT, settings
from app.models import Message


CONCEPT_PROMPT_PATH = Path(AGENT_ROOT) / "app" / "prompts" / "concept_explain.md"
HOME_ORCHESTRATOR_PROMPT_PATH = Path(AGENT_ROOT) / "app" / "prompts" / "home_orchestrator.md"


def _split_prompt_frontmatter(raw: str) -> tuple[dict, str]:
    if not raw.startswith("---"):
        return {}, raw.strip()
    parts = raw.split("---", 2)
    if len(parts) != 3:
        return {}, raw.strip()
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"')
    return meta, parts[2].strip()


def _prompt_version(path: Path, *, default: str = "1.0") -> str:
    meta, _body = _split_prompt_frontmatter(path.read_text(encoding="utf-8"))
    return str(meta.get("version") or default)


CONCEPT_EXPLAIN_PROMPT_VERSION = _prompt_version(CONCEPT_PROMPT_PATH)
HOME_ORCHESTRATOR_PROMPT_VERSION = _prompt_version(HOME_ORCHESTRATOR_PROMPT_PATH)


def _json_compact(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _message_text(message: Message) -> str:
    texts: list[str] = []
    for part in message.content or []:
        if isinstance(part, dict) and part.get("type") == "text":
            texts.append(str(part.get("text") or ""))
    return "".join(texts)


def _prompt_template_body() -> str:
    _meta, body = _split_prompt_frontmatter(CONCEPT_PROMPT_PATH.read_text(encoding="utf-8"))
    return body


def _options_compact(options: list[dict]) -> str:
    values = []
    for option in options:
        values.append(f"{option.get('key')}. {option.get('text')}")
    return "；".join(values) if values else "无"


def _render_system_prompt(snapshot: dict) -> str:
    correct_text = "正确" if bool(snapshot.get("is_correct")) else "错误"
    review_block = ""
    if snapshot.get("source") == "review":
        previous = snapshot.get("previous_answer_snapshot") if isinstance(snapshot.get("previous_answer_snapshot"), dict) else {}
        review_block = (
            f"\n- 这道题在错题本中：累计复习 {snapshot.get('review_count') or 0} 次，"
            f"连续答对 {snapshot.get('consecutive_correct') or 0} 次。\n"
            f"- 上次错在：{previous.get('selected') or '--'} 于 {previous.get('submitted_at') or '--'}。"
        )
    return _prompt_template_body().format(
        question_uid=snapshot.get("question_uid") or "",
        section=snapshot.get("section") or "",
        stem_truncated=snapshot.get("stem") or "",
        options_compact=_options_compact(snapshot.get("options") or []),
        correct_answer=snapshot.get("correct_answer") or "",
        user_answer=snapshot.get("user_answer") or "",
        correct_text=correct_text,
        point_ids=", ".join(snapshot.get("point_ids") or []) or "无",
        analysis_truncated=snapshot.get("analysis") or "无",
        review_block=review_block,
    ).strip()


def build_prompt_messages(*, context_snapshot: dict, history: list[Message]) -> list[dict]:
    prompt_messages = [{"role": "system", "content": _render_system_prompt(context_snapshot)}]
    window_size = max(int(settings.inline_max_turns_window), 1) * 2
    non_system = [message for message in history if message.role in {"user", "assistant"}]
    for message in non_system[-window_size:]:
        text = _message_text(message).strip()
        if not text:
            continue
        prompt_messages.append({"role": message.role, "content": text})
    return prompt_messages


def _home_prompt_template_body() -> str:
    _meta, body = _split_prompt_frontmatter(HOME_ORCHESTRATOR_PROMPT_PATH.read_text(encoding="utf-8"))
    return body


def _render_home_system_prompt(snapshot: dict) -> str:
    profile = snapshot.get("user_profile") if isinstance(snapshot.get("user_profile"), dict) else {}
    today_plan = snapshot.get("today_plan_summary") if isinstance(snapshot.get("today_plan_summary"), dict) else {}
    mastery = snapshot.get("mastery_top3_weak") if isinstance(snapshot.get("mastery_top3_weak"), list) else []
    exam_code = str(profile.get("exam_code") or "").strip()
    return _home_prompt_template_body().format(
        exam_code_label=exam_code or "未设置",
        streak_current=int(profile.get("streak_current") or 0),
        streak_longest=int(profile.get("streak_longest") or 0),
        today_plan_summary_json=_json_compact(today_plan),
        mastery_top3_weak_json=_json_compact(mastery),
    ).strip()


def build_orchestrated_prompt_messages(*, context_snapshot: dict, history: list[Message]) -> list[dict]:
    prompt_messages = [{"role": "system", "content": _render_home_system_prompt(context_snapshot)}]
    window_size = max(int(settings.inline_max_turns_window), 1) * 2
    non_system = [message for message in history if message.role in {"user", "assistant"}]
    for message in non_system[-window_size:]:
        text = _message_text(message).strip()
        if not text:
            continue
        prompt_messages.append({"role": message.role, "content": text})
    return prompt_messages
