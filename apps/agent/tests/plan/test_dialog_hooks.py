from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import select

from app.models import Message, PlanTask, PracticeSession, StudyPlan, Thread, UserProfile
from app.services.plan import dialog_hooks
from app.services.plan.dialog_hooks import (
    emit_exam_year_changed_hook,
    emit_plan_dialog_hook,
    maybe_emit_plan_open_hooks,
)
from app.services.practice_service import _finish_session


def _patch_hook_message(monkeypatch) -> None:
    def fake_hook_message(payload):
        return f"HOOK:{payload['scenario']}:{payload['trigger']}"

    monkeypatch.setattr(dialog_hooks, "_generate_hook_message", fake_hook_message)


def test_plan_dialog_hook_uses_generator_model_and_named_tool_choice(monkeypatch) -> None:
    captured = {}

    async def fake_request_tool_completion(**kwargs):
        captured.update(kwargs)
        return dialog_hooks.deepseek.ToolCall(
            name="speak_plan_dialog_hook",
            arguments={"should_speak": True, "message": "可以把跳过的任务放到下周。"},
        )

    monkeypatch.setattr(dialog_hooks.settings, "deepseek_generator_model", "deepseek-v4-pro")
    monkeypatch.setattr(dialog_hooks.deepseek, "request_tool_completion", fake_request_tool_completion)

    message = dialog_hooks._generate_hook_message({"scenario": "skipped_current_week_transition"})

    assert message == "可以把跳过的任务放到下周。"
    assert captured["model"] == "deepseek-v4-pro"
    assert captured["tool_choice"] == {"type": "function", "function": {"name": "speak_plan_dialog_hook"}}
    assert captured["thinking"] == {"type": "disabled"}


def test_plan_dialog_hook_uses_named_tool_choice_for_v4_flash(monkeypatch) -> None:
    captured = {}

    async def fake_request_tool_completion(**kwargs):
        captured.update(kwargs)
        return dialog_hooks.deepseek.ToolCall(
            name="speak_plan_dialog_hook",
            arguments={"should_speak": False, "message": ""},
        )

    monkeypatch.setattr(dialog_hooks.settings, "deepseek_generator_model", "deepseek-v4-flash")
    monkeypatch.setattr(dialog_hooks.deepseek, "request_tool_completion", fake_request_tool_completion)

    message = dialog_hooks._generate_hook_message({"scenario": "low_practice_score"})

    assert message is None
    assert captured["model"] == "deepseek-v4-flash"
    assert captured["tool_choice"] == {"type": "function", "function": {"name": "speak_plan_dialog_hook"}}
    assert captured["thinking"] == {"type": "disabled"}


def test_emit_plan_dialog_hook_writes_prompt_message_and_meta(sqlite_engine, monkeypatch) -> None:
    _patch_hook_message(monkeypatch)
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home")
        db.add(thread)
        db.flush()

        emitted = emit_plan_dialog_hook(
            db,
            user_id=42,
            thread=thread,
            scenario="low_practice_score",
            trigger="learning_activity_created",
            signature="practice-1",
            context={"practice_result": {"correct": 3, "total": 8}},
        )
        db.flush()

        message = db.scalar(select(Message).where(Message.user_id == 42, Message.role == "assistant"))
        assert emitted is True
        assert message.content == [{"type": "text", "text": "HOOK:low_practice_score:learning_activity_created"}]
        assert message.meta["plan_dialog_hook"]["scenario"] == "low_practice_score"


def test_exam_year_changed_hook_emits_replan_prompt(sqlite_engine, monkeypatch) -> None:
    _patch_hook_message(monkeypatch)
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home")
        db.add_all(
            [
                UserProfile(user_id=42, exam_year=2027),
                thread,
            ]
        )
        db.flush()

        emitted = emit_exam_year_changed_hook(
            db,
            user_id=42,
            thread=thread,
            old_exam_year=2026,
            new_exam_year=2027,
        )
        db.flush()

        message = db.scalar(select(Message).where(Message.user_id == 42, Message.role == "assistant"))
        assert emitted is True
        assert "HOOK:exam_year_changed:profile_exam_year_updated" in str(message.content)


def test_plan_open_hooks_emit_phase_and_primary_subject_prompts(sqlite_engine, monkeypatch) -> None:
    boundary_day = date(2026, 6, 22)
    _patch_hook_message(monkeypatch)
    monkeypatch.setattr(dialog_hooks, "_today_shanghai", lambda: boundary_day)
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home")
        profile = UserProfile(user_id=42, exam_year=2026, primary_subject="DS")
        plan = StudyPlan(
            user_id=42,
            valid_from=boundary_day,
            valid_to=date(2026, 6, 28),
            is_active=True,
            generation_context_json={
                "request": {
                    "context": {
                        "plan_rules": {
                            "phase": "foundation",
                            "daily_minutes_weekday": 120,
                            "daily_minutes_weekend": 240,
                        }
                    }
                }
            },
        )
        db.add_all([thread, profile, plan])
        db.flush()
        for index in range(5):
            db.add(
                PlanTask(
                    plan_id=plan.id,
                    user_id=42,
                    date=boundary_day,
                    section="DS",
                    task_type="lecture",
                    status="done" if index < 5 else "pending",
                    task_source="auto",
                    point_ids=["408-DS-1"],
                    estimated_minutes=40,
                    title=f"DS lecture {index}",
                    sort_order=index,
                )
            )
        db.flush()

        emitted = maybe_emit_plan_open_hooks(db, user_id=42, thread=thread, today=boundary_day)
        db.flush()

        messages = db.scalars(select(Message).where(Message.user_id == 42, Message.role == "assistant")).all()
        assert emitted == 3
        text = str([message.content for message in messages])
        assert "HOOK:phase_duration_question:first_open_after_phase_boundary" in text
        assert "HOOK:cross_week_phase_transition_notice:first_open_after_midweek_phase_change" in text
        assert "HOOK:primary_subject_switch_question:first_open_primary_subject_milestone" in text


def test_low_practice_score_context_is_prepared_when_activity_is_written(sqlite_engine, monkeypatch) -> None:
    _patch_hook_message(monkeypatch)
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="practice")
        plan = StudyPlan(user_id=42, valid_from=date.today(), valid_to=date.today(), is_active=True)
        db.add_all([thread, plan])
        db.flush()
        task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=date.today(),
            section="DS",
            task_type="practice",
            status="in_progress",
            task_source="auto",
            point_ids=["408-DS-1"],
            estimated_minutes=40,
            title="DS 低分练习",
            sort_order=1,
        )
        db.add(task)
        db.flush()
        session = PracticeSession(
            user_id=42,
            thread_id=thread.id,
            plan_task_id=task.id,
            section="DS",
            mode="study",
            total_questions=8,
            correct_count=3,
            total_time_ms=120000,
            strategy_json={"strategy": "by_points", "question_uids": []},
        )
        db.add(session)
        db.flush()

        _summary_card, follow_up_messages, _patches, title = _finish_session(
            db,
            user_id=42,
            session=session,
            now=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
        )
        db.flush()

        assert task.status == "done"
        assert title == "DS 低分练习"
        assert follow_up_messages == [[{"type": "text", "text": "HOOK:low_practice_score:learning_activity_created"}]]
