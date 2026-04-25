from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from sqlalchemy import select

from app.models import (
    DailyRetrospective,
    LearningActivity,
    Message,
    PlanGeneration,
    PlanTask,
    StudyPlan,
    Thread,
    UserKnowledgeState,
    UserProfile,
    WrongBookItem,
)
from app.scheduler import jobs
from app.scheduler.runtime import SchedulerService
from app.services.plan import build_pending_plan_card
from app.services.thread_events import emit_assistant_message


def _patch_no_immersion(monkeypatch) -> None:
    from app.orchestrator.nodes import immersion as immersion_node

    class NoLockState:
        def get_immersion_lock(self, user_id: int):
            return None

    monkeypatch.setattr(immersion_node, "get_session_state", lambda: NoLockState())


def _patch_persist_session(monkeypatch, SessionLocal) -> None:
    from app.orchestrator.nodes import persist as persist_node

    monkeypatch.setattr(persist_node, "SessionLocal", SessionLocal)


def _seed_completed_home(db, *, user_id: int = 42) -> Thread:
    profile = db.get(UserProfile, user_id)
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
    profile.onboarding_status = "completed"
    thread = db.scalar(select(Thread).where(Thread.user_id == user_id, Thread.kind == "home"))
    if thread is None:
        thread = Thread(user_id=user_id, kind="home")
        db.add(thread)
        db.flush()
    return thread


def _latest_card(SessionLocal, *, card_type: str) -> dict:
    with SessionLocal() as db:
        messages = db.scalars(select(Message).order_by(Message.created_at.desc())).all()
        for message in messages:
            for part in reversed(message.content or []):
                if isinstance(part, dict) and part.get("card_type") == card_type:
                    return part
    raise AssertionError(f"{card_type} not found")


def test_scheduler_health_endpoint(app_client) -> None:
    response = app_client.get("/api/v1/scheduler/healthz")

    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is True
    assert body["running"] is False
    assert body["timezone"] == "Asia/Shanghai"
    assert body["jobs"] == []
    assert isinstance(body["last_runs"], dict)


def test_scheduler_service_registers_jobs_and_last_run(monkeypatch) -> None:
    service = SchedulerService()
    monkeypatch.setattr("app.core.config.settings.scheduler_enabled", True)

    service.start()
    try:
        health = service.health()
        job_ids = {job["id"] for job in health["jobs"]}
        assert {
            "daily_retrospective_2230",
            "wrong_book_due_0000",
            "plan_expiry_0010",
            "weekly_autopilot_generate",
            "async_retry_plan_generation",
            "proactive_scan",
        } <= job_ids

        service._recorded("probe", lambda: jobs.JobResult(scanned_users=1, triggered_users=1))()
        last_runs = service.health()["last_runs"]
        assert last_runs["probe"]["status"] == "ok"
        assert last_runs["probe"]["result"]["triggered_users"] == 1
    finally:
        service.shutdown()


def test_daily_retrospective_job_generates_card_through_langgraph(
    sqlite_engine,
    monkeypatch,
) -> None:
    _, SessionLocal = sqlite_engine
    _patch_no_immersion(monkeypatch)
    _patch_persist_session(monkeypatch, SessionLocal)
    local_today = date(2026, 4, 25)
    with SessionLocal() as db:
        home = _seed_completed_home(db)
        db.add(
            LearningActivity(
                user_id=42,
                type="practice",
                ref_type="practice_session",
                ref_id="practice-yesterday",
                duration_ms=30 * 60 * 1000,
                alignment="aligned",
                occurred_at=datetime(2026, 4, 24, 10, 0, tzinfo=UTC),
            )
        )
        home_thread_id = str(home.id)
        db.commit()

    result = jobs.run_daily_retrospective_job(
        now=datetime(2026, 4, 25, 22, 30, tzinfo=UTC),
        session_factory=SessionLocal,
    )

    assert result.triggered_users == 1
    with SessionLocal() as db:
        row = db.scalar(select(DailyRetrospective).where(DailyRetrospective.user_id == 42))
        assert row is not None
        assert row.local_date == local_today - timedelta(days=1)
    card = _latest_card(SessionLocal, card_type="daily_retrospective")
    assert card["payload"]["retrospective_id"] == str(row.id)
    assert card["state"] == "pending"
    assert home_thread_id


def test_daily_retrospective_job_is_idempotent(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_no_immersion(monkeypatch)
    _patch_persist_session(monkeypatch, SessionLocal)
    with SessionLocal() as db:
        _seed_completed_home(db)
        db.add(
            DailyRetrospective(
                user_id=42,
                local_date=date(2026, 4, 24),
                status="pending",
            )
        )
        db.commit()

    result = jobs.run_daily_retrospective_job(
        now=datetime(2026, 4, 25, 22, 30, tzinfo=UTC),
        session_factory=SessionLocal,
    )

    assert result.triggered_users == 0
    assert result.skipped_users == 1


def test_daily_retrospective_job_defers_during_immersion(sqlite_engine, monkeypatch) -> None:
    from app.state.redis_client import ImmersionLock

    _, SessionLocal = sqlite_engine
    _patch_persist_session(monkeypatch, SessionLocal)

    class LockedState:
        def get_immersion_lock(self, user_id: int):
            return ImmersionLock(user_id=user_id, card_id="question-card-1", thread_id="practice")

    captured = []
    monkeypatch.setattr("app.orchestrator.nodes.immersion.get_session_state", lambda: LockedState())
    monkeypatch.setattr(
        "app.orchestrator.nodes.defer.enqueue_deferred_event",
        lambda user_id, event, reason=None: captured.append((user_id, event, reason)) or 1,
    )
    with SessionLocal() as db:
        _seed_completed_home(db)
        db.add(
            LearningActivity(
                user_id=42,
                type="practice",
                ref_type="practice_session",
                ref_id="practice-yesterday",
                duration_ms=10 * 60 * 1000,
                alignment="aligned",
                occurred_at=datetime(2026, 4, 24, 10, 0, tzinfo=UTC),
            )
        )
        db.commit()

    result = jobs.run_daily_retrospective_job(
        now=datetime(2026, 4, 25, 22, 30, tzinfo=UTC),
        session_factory=SessionLocal,
    )

    assert result.triggered_users == 1
    assert captured
    assert captured[0][0] == 42
    assert captured[0][2] == "immersion_lock:scheduler"


def test_wrong_book_due_job_updates_rules_and_syncs_card(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_no_immersion(monkeypatch)
    _patch_persist_session(monkeypatch, SessionLocal)
    now = datetime(2026, 4, 25, 0, 0, tzinfo=UTC)
    with SessionLocal() as db:
        _seed_completed_home(db)
        db.add_all(
            [
                WrongBookItem(
                    id=8101,
                    user_id=42,
                    exam_code="408",
                    question_uid="q_db0fa589c7064116b7e5b751f97c8778",
                    year=2026,
                    question_id=1,
                    next_review_at=now - timedelta(minutes=5),
                    manual_mastered=True,
                ),
                WrongBookItem(
                    id=8102,
                    user_id=42,
                    exam_code="408",
                    question_uid="q_36e8a53e470e45dd9d2d438fb8554271",
                    year=2026,
                    question_id=2,
                    next_review_at=now - timedelta(minutes=5),
                ),
                UserKnowledgeState(
                    user_id=42,
                    point_id="408-DS-4-2",
                    mastery_score=0.95,
                    confidence=0.9,
                ),
            ]
        )
        db.commit()

    result = jobs.run_wrong_book_due_job(
        now=now,
        session_factory=SessionLocal,
        sleep_fn=lambda _seconds: None,
    )

    assert result.triggered_users == 1
    assert result.details["graduated"] == 1
    assert result.details["mastery_skipped"] == 1
    with SessionLocal() as db:
        graduated = db.get(WrongBookItem, 8101)
        skipped = db.get(WrongBookItem, 8102)
        assert graduated.mastered is True
        assert graduated.next_review_at is None
        assert skipped.mastered is False
        skipped_next_review_at = skipped.next_review_at
        if skipped_next_review_at.tzinfo is None:
            skipped_next_review_at = skipped_next_review_at.replace(tzinfo=UTC)
        assert skipped_next_review_at > now
    card = _latest_card(SessionLocal, card_type="wrong_book_card")
    assert card["payload"]["total_open_count"] == 1


def test_plan_expiry_job_generates_pending_plan(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_no_immersion(monkeypatch)
    _patch_persist_session(monkeypatch, SessionLocal)
    submitted = []
    with SessionLocal() as db:
        _seed_completed_home(db)
        plan = StudyPlan(
            user_id=42,
            valid_from=date(2026, 4, 1),
            valid_to=date(2026, 4, 24),
            is_active=True,
            generation_context_json={"rationale": "旧计划"},
        )
        db.add(plan)
        db.commit()

    result = jobs.run_plan_expiry_job(
        now=datetime(2026, 4, 25, 0, 10, tzinfo=UTC),
        session_factory=SessionLocal,
        submit_generation=lambda **kwargs: submitted.append(kwargs),
    )

    assert result.triggered_users == 1
    with SessionLocal() as db:
        generation = db.scalar(select(PlanGeneration).where(PlanGeneration.user_id == 42))
        assert generation is not None
        assert generation.status == "pending"
    card = _latest_card(SessionLocal, card_type="plan_card")
    assert card["state"] == "pending"
    assert submitted[0]["generation_id"] == str(generation.id)
    assert submitted[0]["card_id"] == card["card_id"]


def test_plan_expiry_job_skips_pending_and_stage_metadata(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_no_immersion(monkeypatch)
    _patch_persist_session(monkeypatch, SessionLocal)
    with SessionLocal() as db:
        _seed_completed_home(db)
        db.add(
            StudyPlan(
                user_id=42,
                valid_from=date(2026, 4, 1),
                valid_to=date(2026, 4, 24),
                is_active=True,
                generation_context_json={"current_stage": {"end_date": "2026-04-24"}},
            )
        )
        db.add(
            PlanGeneration(
                id=UUID("11111111-1111-4111-8111-111111111111"),
                user_id=42,
                status="pending",
                model="deepseek-v4-pro",
                prompt_version="1.0",
            )
        )
        db.commit()

    result = jobs.run_plan_expiry_job(
        now=datetime(2026, 4, 25, 0, 10, tzinfo=UTC),
        session_factory=SessionLocal,
        submit_generation=lambda **_kwargs: None,
    )

    assert result.triggered_users == 0
    assert result.skipped_users == 1


def test_weekly_autopilot_generate_marks_rollover_and_submits_generation(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_no_immersion(monkeypatch)
    _patch_persist_session(monkeypatch, SessionLocal)
    submitted = []
    with SessionLocal() as db:
        _seed_completed_home(db)
        profile = db.get(UserProfile, 42)
        profile.plan_autopilot_adopted_at = datetime(2026, 4, 20, 8, 0, tzinfo=UTC)
        plan = StudyPlan(
            user_id=42,
            valid_from=date(2026, 4, 20),
            valid_to=date(2026, 4, 26),
            is_active=True,
            generation_context_json={"rationale": "本周计划"},
        )
        db.add(plan)
        db.flush()
        task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=date(2026, 4, 25),
            section="DS",
            task_type="practice",
            task_source="auto",
            point_ids=["408-DS-1"],
            estimated_minutes=30,
            title="线性表练习",
            sort_order=1,
        )
        db.add(task)
        db.commit()
        task_id = str(task.id)

    result = jobs.weekly_autopilot_generate(
        now=datetime(2026, 4, 26, 22, 0, tzinfo=UTC),
        session_factory=SessionLocal,
        submit_generation=lambda **kwargs: submitted.append(kwargs),
    )

    assert result.triggered_users == 1
    assert result.details["rollover_candidates"] == 1
    with SessionLocal() as db:
        task = db.get(PlanTask, UUID(task_id))
        generation = db.scalar(select(PlanGeneration).where(PlanGeneration.user_id == 42))
        assert task.status == "rolled_over"
        assert generation.response_json["autopilot_scheduled"] is True
        assert generation.response_json["rollover_task_ids"] == [task_id]
    card = _latest_card(SessionLocal, card_type="plan_card")
    assert card["state"] == "pending"
    assert submitted[0]["generation_id"] == str(generation.id)


def test_async_retry_plan_generation_triggers_tiered_retry(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    submitted = []
    started_at = datetime(2026, 4, 25, 10, 0, tzinfo=UTC)
    with SessionLocal() as db:
        home = _seed_completed_home(db)
        generation = PlanGeneration(
            user_id=42,
            status="pending",
            model="deepseek-v4-pro",
            prompt_version="1.0",
            started_at=started_at,
        )
        db.add(generation)
        db.flush()
        emit_assistant_message(
            db,
            thread=home,
            content=[build_pending_plan_card(generation_id=str(generation.id), diagnostic_test_id=None)],
        )
        db.commit()
        generation_id = str(generation.id)

    result = jobs.async_retry_plan_generation(
        now=started_at + timedelta(minutes=6),
        session_factory=SessionLocal,
        submit_generation=lambda **kwargs: submitted.append(kwargs),
    )

    assert result.triggered_users == 1
    assert result.details["tier_1"] == 1
    assert submitted[0]["generation_id"] == generation_id
    with SessionLocal() as db:
        generation = db.get(PlanGeneration, UUID(generation_id))
        assert generation.response_json["async_retry"]["tier"] == 1


def test_async_retry_plan_generation_emits_failure_dialog_after_two_hours(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    started_at = datetime(2026, 4, 25, 10, 0, tzinfo=UTC)
    with SessionLocal() as db:
        _seed_completed_home(db)
        generation = PlanGeneration(
            user_id=42,
            status="pending",
            model="deepseek-v4-pro",
            prompt_version="1.0",
            started_at=started_at,
            response_json={"async_retry": {"tier": 3}},
        )
        db.add(generation)
        db.commit()
        generation_id = str(generation.id)

    result = jobs.async_retry_plan_generation(
        now=started_at + timedelta(hours=2, minutes=5),
        session_factory=SessionLocal,
        submit_generation=lambda **_kwargs: None,
    )

    assert result.triggered_users == 1
    assert result.details["failed_dialogs"] == 1
    with SessionLocal() as db:
        generation = db.get(PlanGeneration, UUID(generation_id))
        messages = db.scalars(select(Message).where(Message.user_id == 42).order_by(Message.created_at.desc())).all()
        assert generation.status == "failed"
        assert generation.error_code == "async_retry_exhausted"
        assert any("反复尝试 2 小时" in str(message.content) for message in messages)
