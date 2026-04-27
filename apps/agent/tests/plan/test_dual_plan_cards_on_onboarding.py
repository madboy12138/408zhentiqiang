from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from sqlalchemy import select

from app.models import Message, PlanGeneration, Thread, ThreadEvent
from app.services import background_tasks
from app.services.deepseek import ToolCall
from app.services.onboarding.runner import run_onboarding_turn
from app.services.thread_service import format_sse_event, hydrate_thread_event_payload, load_message_roles_for_events


_POINT_IDS_BY_SECTION = {
    "DS": "ds.linear.array",
    "CO": "co.number.representation",
    "OS": "os.process.state",
    "CN": "cn.arch.layering",
}


def test_done_plan_emits_long_term_and_weekly_plan_cards(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    submitted = []
    thread_id, user_message_id = _insert_home_thread_and_user_message(SessionLocal)

    monkeypatch.setattr("app.services.onboarding.runner.SessionLocal", SessionLocal)
    monkeypatch.setattr("app.services.plan.orchestrator.SessionLocal", SessionLocal)
    monkeypatch.setattr("app.services.plan.llm.SessionLocal", SessionLocal)
    monkeypatch.setattr("app.services.plan.llm.now_utc", lambda: datetime(2026, 4, 27, 2, 0, tzinfo=UTC))
    monkeypatch.setattr(background_tasks, "submit", lambda factory: submitted.append(factory))
    monkeypatch.setattr("app.services.deepseek.chat_completion_json", _fake_onboarding_json)
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", _fake_plan_tool_completion)

    asyncio.run(
        asyncio.wait_for(
            run_onboarding_turn(
                thread_id=thread_id,
                user_id=42,
                user_message_id=user_message_id,
            ),
            timeout=5,
        )
    )
    assert len(submitted) == 2

    for factory in submitted:
        asyncio.run(asyncio.wait_for(factory(), timeout=5))

    stream_text = _thread_sse_text(SessionLocal, thread_id=thread_id)
    active_modes = _active_plan_update_modes(stream_text)
    assert active_modes == {"long_term", "weekly"}

    with SessionLocal() as db:
        generations = db.query(PlanGeneration).filter(PlanGeneration.user_id == 42).all()
        assert {generation.mode for generation in generations} == {"long_term", "weekly"}
        assert all(generation.status == "succeeded" for generation in generations)


def _insert_home_thread_and_user_message(SessionLocal):
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home")
        db.add(thread)
        db.flush()
        message = Message(
            thread_id=thread.id,
            user_id=42,
            role="user",
            content=[
                {
                    "type": "text",
                    "text": "我 2027 年考 408，四科基础一般，工作日 2 小时，周末 4 小时，直接生成计划。",
                }
            ],
        )
        db.add(message)
        db.commit()
        return thread.id, message.id


def _thread_sse_text(SessionLocal, *, thread_id: UUID) -> str:
    with SessionLocal() as db:
        rows = db.scalars(
            select(ThreadEvent).where(ThreadEvent.thread_id == thread_id).order_by(ThreadEvent.seq.asc())
        ).all()
        role_by_message_id = load_message_roles_for_events(db, rows)
        return "".join(
            format_sse_event(
                seq=row.seq,
                event_name=row.event_name,
                payload=hydrate_thread_event_payload(row, role_by_message_id),
            )
            for row in rows
        )


async def _fake_onboarding_json(*, messages, **_kwargs):
    payload = json.loads(messages[-1]["content"])
    user_text = (
        "我 2027 年考 408，四科基础一般，工作日 2 小时，周末 4 小时，直接生成计划。"
    )
    if "next_action" in payload:
        return {
            "reply": "好的，正在同时生成全局路径和本周计划。",
            "user_intent": "ask_for_plan",
            "last_question_topic": "action",
            "signals": {"mentioned": [], "implied": [], "stated": []},
        }
    if "signals" in payload:
        return {
            "candidate_slots": [
                {"field": "sections.DS", "value": "basic", "confidence": "high", "evidence": user_text, "evidence_span": "四科基础一般", "commit_policy": "commit_now"},
                {"field": "sections.CO", "value": "basic", "confidence": "high", "evidence": user_text, "evidence_span": "四科基础一般", "commit_policy": "commit_now"},
                {"field": "sections.OS", "value": "basic", "confidence": "high", "evidence": user_text, "evidence_span": "四科基础一般", "commit_policy": "commit_now"},
                {"field": "sections.CN", "value": "basic", "confidence": "high", "evidence": user_text, "evidence_span": "四科基础一般", "commit_policy": "commit_now"},
                {"field": "daily_minutes_weekday", "value": 120, "confidence": "high", "evidence": user_text, "evidence_span": "工作日 2 小时", "commit_policy": "commit_now"},
                {"field": "daily_minutes_weekend", "value": 240, "confidence": "high", "evidence": user_text, "evidence_span": "周末 4 小时", "commit_policy": "commit_now"},
                {"field": "learning_mode", "value": "sequential", "confidence": "high", "evidence": user_text, "evidence_span": "直接生成计划", "commit_policy": "commit_now"},
                {"field": "primary_subject", "value": "DS", "confidence": "high", "evidence": user_text, "evidence_span": "四科基础一般", "commit_policy": "commit_now"},
                {"field": "exam_year", "value": 2027, "confidence": "high", "evidence": user_text, "evidence_span": "2027 年", "commit_policy": "commit_now"},
            ],
        }
    return {"reply": "好的，正在同时生成全局路径和本周计划。"}


async def _fake_plan_tool_completion(*, messages, tools, **_kwargs):
    tool_names = {tool["function"]["name"] for tool in tools}
    payload = json.loads(messages[-1]["content"])
    if "submit_long_term_outline" in tool_names:
        return ToolCall(name="submit_long_term_outline", arguments=_outline_arguments(payload["phase_windows"]))
    valid_from = date.fromisoformat(payload["valid_from"])
    return ToolCall(name="submit_plan", arguments=_weekly_arguments(valid_from))


def _outline_arguments(phase_windows: list[dict]) -> dict:
    return {
        "rationale": "先补四科基础，再用真题强化，最后以模考和错题回炉稳定输出。",
        "phases": [
            {
                **window,
                "primary_subjects": ["DS", "CO"] if window["phase_id"] == "foundation" else ["OS", "CN", "DS"],
                "goals": ["完成高频点首轮", "建立知识框架", "形成复盘节奏"],
                "key_milestones": ["阶段目标验收"],
            }
            for window in phase_windows
        ],
    }


def _weekly_arguments(valid_from: date) -> dict:
    sections = ["DS", "CO", "OS", "CN", "DS", "CO", "OS"]
    tasks = []
    for index, section in enumerate(sections):
        tasks.append(
            {
                "date": (valid_from + timedelta(days=index)).isoformat(),
                "section": section,
                "task_type": "lecture" if index % 2 == 0 else "practice",
                "exam_code": "408",
                "mock_exam_year": None,
                "title": f"{section} 基础任务 {index + 1}",
                "estimated_minutes": 90,
                "point_ids": [_POINT_IDS_BY_SECTION[section]],
                "narrative": "按本周节奏完成基础学习。",
            }
        )
    return {"rationale": "前 3 天冷启动温和,后续恢复；先把主攻科基础补起来。", "tasks": tasks}


def _active_plan_update_modes(stream_text: str) -> set[str]:
    modes = set()
    for line in stream_text.splitlines():
        if not line.startswith("data:"):
            continue
        payload = json.loads(line.removeprefix("data:"))
        patch = payload.get("patch") if isinstance(payload, dict) else None
        if not isinstance(patch, dict) or patch.get("state") != "active":
            continue
        patch_payload = patch.get("payload") if isinstance(patch.get("payload"), dict) else {}
        if patch_payload.get("error") is None and patch_payload.get("mode") in {"long_term", "weekly"}:
            modes.add(patch_payload["mode"])
    return modes
