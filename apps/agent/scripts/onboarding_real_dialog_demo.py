"""单 case 真实链路 onboarding 对话演示。

复用 onboarding_batch_probe 的临时 SQLite + run_onboarding_turn 链路，
用 .env 里现成的 DeepSeek 配置跑真实 LLM，输入是手写的真实用户 turn 序列，
打印 agent 真实回复。仅供本地交互式 demo，不写持久化报告。
"""
from __future__ import annotations

# ruff: noqa: E402

import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable
from uuid import UUID, uuid4

AGENT_ROOT = Path(__file__).resolve().parents[1]
if str(AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(AGENT_ROOT))

from app.core.config import AGENT_DEFAULT_TASK, llm_task_config

from scripts.onboarding_batch_probe import (
    _build_temp_session_factory,
    _case_snapshot,
    _create_home_thread,
    _insert_seed_user,
    _message_count,
    _messages_after,
    _seed_diagnostic_questions,
    _write_user_turn,
    patch_session_factory,
)

USER_ID = 900_001
USER_TURNS: list[str] = [
    "我是 2027 年考 408。数据结构本科上过，记得一点；计组完全没碰过；操作系统大概过了一遍，但不太稳；网络稍微好一点点。",
    "工作日下班后两小时差不多，周末没太想好，反正比工作日多。",
    "等下，数据结构其实没那么熟，就是知道点皮毛。学习顺序你帮我定吧，我没偏好，按弱项排就行。",
    "诊断先跳过吧，给我 PlanCard。",
]


def _summarize_part(part: dict[str, Any]) -> str:
    if part.get("type") == "text":
        return str(part.get("text") or "")
    if part.get("type") == "card":
        card_type = part.get("card_type") or "?"
        state = part.get("state") or "?"
        card_id = part.get("card_id") or "?"
        payload = part.get("payload") if isinstance(part.get("payload"), dict) else {}
        if card_type == "plan_card":
            tasks = payload.get("tasks") if isinstance(payload.get("tasks"), list) else []
            head = tasks[:3]
            preview = "; ".join(
                f"{t.get('date')} {t.get('section')} {t.get('title')} ({t.get('estimated_minutes')}m)"
                for t in head
                if isinstance(t, dict)
            )
            return (
                f"[card plan_card state={state} plan_id={payload.get('plan_id')} "
                f"tasks={len(tasks)} preview: {preview}]"
            )
        if card_type == "diagnostic_test_card":
            return f"[card diagnostic_test_card state={state} card_id={card_id}]"
        if card_type == "chips":
            return f"[chips: {payload.get('chip_set_id')}]"
        return f"[card {card_type} state={state}]"
    return f"[part {part.get('type')!r}]"


def _print_message(msg: dict[str, Any]) -> None:
    role = msg.get("role") or "?"
    parts = msg.get("content") or []
    label = {"user": "用户", "assistant": "Agent"}.get(role, role)
    blocks = [_summarize_part(p) for p in parts if isinstance(p, dict)]
    print(f"  [{label}]")
    for block in blocks:
        for line in block.splitlines() or [""]:
            print(f"    {line}")


async def main() -> int:
    if not llm_task_config(AGENT_DEFAULT_TASK).api_key:
        print("LLM_AGENT_DEFAULT_API_KEY 未配置，无法跑真实链路", file=sys.stderr)
        return 2

    db_path = Path(tempfile.gettempdir()) / f"onboarding-real-demo-{uuid4().hex}.db"
    engine, SessionLocal = _build_temp_session_factory(db_path)
    patch_session_factory(SessionLocal)

    with SessionLocal() as db:
        _seed_diagnostic_questions(db)
        _insert_seed_user(db, user_id=USER_ID, account="onboarding_real_demo")
        db.commit()

    from app.services import background_tasks
    from app.services.onboarding.runner import run_onboarding_turn

    pending_factories: list[Callable[[], Any]] = []
    original_submit = background_tasks.submit
    background_tasks.submit = lambda factory: pending_factories.append(factory)

    try:
        thread_id = _create_home_thread(SessionLocal, user_id=USER_ID)
        print(f"thread_id={thread_id}\n")
        print("=== 开场 ===")
        opening = _messages_after(SessionLocal, thread_id=thread_id, offset=0)
        for msg in opening:
            _print_message(msg)
        print()

        for index, user_text in enumerate(USER_TURNS, start=1):
            before = _message_count(SessionLocal, thread_id=thread_id)
            started = time.perf_counter()
            user_message_id = _write_user_turn(
                SessionLocal,
                thread_id=thread_id,
                user_id=USER_ID,
                text_value=user_text,
            )
            await run_onboarding_turn(
                thread_id=UUID(str(thread_id)),
                user_id=USER_ID,
                user_message_id=user_message_id,
            )
            while pending_factories:
                await pending_factories.pop(0)()

            duration_ms = int((time.perf_counter() - started) * 1000)
            new_msgs = _messages_after(SessionLocal, thread_id=thread_id, offset=before)
            snapshot = _case_snapshot(SessionLocal, user_id=USER_ID)

            print(f"=== Turn {index}（{duration_ms} ms） ===")
            for msg in new_msgs:
                _print_message(msg)

            committed = {
                "fsm_stage": snapshot.get("fsm_stage"),
                "product_stage": snapshot.get("product_stage"),
                "profile": snapshot.get("profile"),
                "self_assessment": snapshot.get("self_assessment"),
                "plan_generation_status": (snapshot.get("plan_generation") or {}).get("status"),
                "plan_task_count": (snapshot.get("study_plan") or {}).get("task_count"),
            }
            print("  [snapshot] " + json.dumps(committed, ensure_ascii=False))
            print()

            plan_card = snapshot.get("plan_card") or {}
            payload = plan_card.get("payload") if isinstance(plan_card.get("payload"), dict) else {}
            if plan_card.get("state") == "active" and payload.get("plan_id"):
                break

        return 0
    finally:
        background_tasks.submit = original_submit
        engine.dispose()
        for suffix in ("", "-wal", "-shm"):
            target = db_path.with_suffix(db_path.suffix + suffix) if suffix else db_path
            try:
                os.remove(target)
            except FileNotFoundError:
                pass


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
