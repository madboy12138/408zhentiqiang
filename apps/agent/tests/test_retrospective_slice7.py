from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select

from app.cards.daily_retrospective import DAILY_RETROSPECTIVE_CARD_TYPE
from app.cards.plan_adjustment import PLAN_ADJUSTMENT_CARD_TYPE
from app.cards.plan_card import PLAN_CARD_TYPE
from app.models import (
    DailyRetrospective,
    LearningActivity,
    Message,
    PlanAdjustmentCandidate,
    PlanTask,
    StudyPlan,
    Thread,
    ThreadEvent,
    UserKnowledgeState,
)
from app.services.plan import build_plan_card_from_plan
from app.services.plan.adjustment_center import sync_plan_adjustment_card_on_home
from app.services.retrospective_service import (
    _next_day_plan_context,
    build_daily_retrospective_card,
    try_build_daily_retrospective,
)
from app.services.plan.candidates import dismiss_plan_candidate, upsert_review_task_candidate
from app.services.thread_events import emit_assistant_message
from tests.helpers import create_home_thread, find_first_card, post_card_action, read_thread_stream


TODAY = date(2026, 4, 22)
YESTERDAY = date(2026, 4, 21)


def _at(day: date, hour: int = 12) -> datetime:
    return datetime(day.year, day.month, day.day, hour, 0, tzinfo=UTC)


def _seed_active_plan(db, *, user_id: int = 42) -> StudyPlan:
    plan = StudyPlan(
        user_id=user_id,
        valid_from=YESTERDAY,
        valid_to=TODAY + timedelta(days=14),
        is_active=True,
        generation_context_json={"rationale": "测试计划"},
    )
    db.add(plan)
    db.flush()
    return plan


def _seed_activity(db, *, user_id: int = 42, occurred_at: datetime | None = None, duration_ms: int = 120000) -> None:
    db.add(
        LearningActivity(
            user_id=user_id,
            type="concept_explained",
            ref_type="concept_explanation",
            ref_id="concept-1",
            duration_ms=duration_ms,
            alignment="aligned",
            occurred_at=occurred_at or _at(YESTERDAY),
        )
    )


def _seed_retrospective(db, *, user_id: int = 42, local_date: date = YESTERDAY, status: str = "active") -> DailyRetrospective:
    row = DailyRetrospective(
        user_id=user_id,
        local_date=local_date,
        status=status,
        total_minutes=20,
        activity_count=2,
        plan_completion_rate=0.5,
        evidence_json={
            "practice": {"session_count": 0, "correct": 0, "total": 0, "duration_ms": 0},
            "review": {"session_count": 0, "correct": 0, "total": 0, "mastered_added": 0, "duration_ms": 0},
            "concept_explained": {"turn_count": 2, "duration_ms": 1200000},
            "diagnostic": {"completed": False, "count": 0},
            "self_assessment": {"submitted": False, "count": 0},
            "plan_adoption": {"count": 0},
        },
        alignment_breakdown_json={"aligned_pct": 1.0, "ad_hoc_pct": 0.0, "deviation_point_ids": []},
        mastery_delta_json={"top_improved": [], "top_dropped": []},
        wrong_book_delta_json={"added_count": 0, "point_ids": []},
        streak_snapshot_json={"current_streak_days": 2, "longest_streak_days": 3, "previous_best_hit_today": False},
        plan_tasks_snapshot_json=[],
        agent_summary_json={"affirmation": "完成了复盘", "issue": "偏离较少", "suggestion": "保持节奏"},
        next_day_suggestions_json=["复习错题"],
    )
    db.add(row)
    db.flush()
    return row


def _emit_retrospective_card(SessionLocal, *, home_thread_id: str, row_id: str) -> dict:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == UUID(str(home_thread_id))))
        row = db.scalar(select(DailyRetrospective).where(DailyRetrospective.id == UUID(str(row_id))))
        card = build_daily_retrospective_card(row, db=db)
        emit_assistant_message(db, thread=thread, content=[card])
        db.commit()
        return card


def _latest_card(SessionLocal, *, card_type: str = DAILY_RETROSPECTIVE_CARD_TYPE, state: str | None = None) -> dict:
    with SessionLocal() as db:
        messages = db.scalars(select(Message).where(Message.user_id == 42).order_by(Message.created_at.desc())).all()
        for message in messages:
            for part in reversed(message.content or []):
                if isinstance(part, dict) and part.get("card_type") == card_type:
                    if state is not None and part.get("state") != state:
                        continue
                    return part
    raise AssertionError("card not found")


def test_next_day_plan_context_includes_policy_focus(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        row = _seed_retrospective(db)
        row.wrong_book_delta_json = {"added_count": 2, "point_ids": ["408-DS-P1", "408-DS-P2", "408-DS-P1"]}
        db.add_all(
            [
                UserKnowledgeState(
                    user_id=42,
                    point_id="408-OS-P3",
                    mastery_score=Decimal("0.100"),
                    confidence=Decimal("0.900"),
                    last_activity_at=_at(YESTERDAY),
                    updated_at=_at(YESTERDAY),
                ),
                UserKnowledgeState(
                    user_id=42,
                    point_id="408-DS-P2",
                    mastery_score=Decimal("0.200"),
                    confidence=Decimal("0.900"),
                    last_activity_at=_at(YESTERDAY),
                    updated_at=_at(YESTERDAY),
                ),
            ]
        )
        db.flush()

        context = _next_day_plan_context(db, row=row, target_date=TODAY, rolled_tasks=[])

    assert context["policy_focus"] == {
        "source": "retrospective_signals",
        "new_wrong_book_point_ids": ["408-DS-P1", "408-DS-P2"],
        "weakest_point_ids": ["408-OS-P3", "408-DS-P2"],
        "focus_point_ids": ["408-DS-P1", "408-DS-P2", "408-OS-P3"],
    }
    assert context["plan_adjustment_candidates"] == []


def test_next_day_plan_context_includes_plan_adjustment_candidates(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        row = _seed_retrospective(db)
        candidate = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-retro-candidate",
                "section": "DS",
                "question_uids": ["q-retro-1"],
                "wrong_question_uids": ["q-retro-1"],
                "point_ids": ["408-DS-P1"],
                "title": "复习：线性表练习",
                "next_suggestion": "建议复习本次错题。",
            },
        )

        context = _next_day_plan_context(db, row=row, target_date=TODAY, rolled_tasks=[])

    assert context["plan_adjustment_candidates"] == [
        {
            "candidate_id": str(candidate.id),
            "kind": "review_task",
            "source": "plan_policy_low_practice_score",
            "source_ref_type": "practice_session",
            "source_ref_id": "practice-retro-candidate",
            "status": "pending",
            "target_date": candidate.target_date.isoformat(),
            "title": "复习：线性表练习",
            "section": "DS",
            "question_uids": ["q-retro-1"],
            "wrong_question_uids": ["q-retro-1"],
            "point_ids": ["408-DS-P1"],
            "estimated_minutes": 20,
            "estimated_minutes_delta": 0,
            "affected_task_ids": [],
            "affected_task_titles": [],
            "metrics": {},
            "next_suggestion": "建议复习本次错题。",
            "primary_action_label": "加入计划",
            "session_id": "practice-retro-candidate",
            "source_plan_task_id": None,
            "accuracy": None,
        }
    ]


def test_zero_activity_day_does_not_generate_retrospective(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr("app.services.retrospective_service._today_utc", lambda: TODAY)
    monkeypatch.setattr("app.services.retrospective_service.background_tasks.submit", lambda _factory: None)
    with SessionLocal() as db:
        _seed_active_plan(db)
        db.commit()

    thread = create_home_thread(app_client)
    stream_text = read_thread_stream(app_client, thread_id=thread["id"])

    assert DAILY_RETROSPECTIVE_CARD_TYPE not in stream_text
    with SessionLocal() as db:
        count = db.scalar(select(func.count()).select_from(DailyRetrospective))
    assert count == 0


def test_activity_day_generates_pending_retrospective_before_greeting(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr("app.services.retrospective_service._today_utc", lambda: TODAY)
    monkeypatch.setattr("app.services.retrospective_service.background_tasks.submit", lambda _factory: None)
    with SessionLocal() as db:
        _seed_active_plan(db)
        _seed_activity(db)
        db.commit()

    thread = create_home_thread(app_client)
    stream_text = read_thread_stream(app_client, thread_id=thread["id"])

    # v2.3 附录 B.9.1: greeting 已下线为首页 Header；只验证 daily_retrospective 正常 emit。
    assert '"card_type":"daily_retrospective"' in stream_text
    card = find_first_card(SessionLocal, card_type=DAILY_RETROSPECTIVE_CARD_TYPE)
    assert card["state"] == "pending"
    assert card["payload"]["status"] == "pending"
    assert card["payload"]["agent_summary"] is None
    with SessionLocal() as db:
        row = db.scalar(select(DailyRetrospective).where(DailyRetrospective.user_id == 42))
    assert row.status == "pending"
    assert row.local_date == YESTERDAY


def test_retrospective_llm_success_patches_card_without_dropping_segments(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr("app.services.retrospective_service._today_utc", lambda: TODAY)
    monkeypatch.setattr("app.services.retrospective_service.SessionLocal", SessionLocal)

    def run_now(factory):
        asyncio.run(factory())

    async def fake_json_completion(**_kwargs):
        return {
            "affirmation": "完成 1 项学习活动。",
            "issue": "计划完成度还可以提高。",
            "suggestion": "明天先复习错题。",
            "next_day_suggestions": ["复习错题", "做一组练习"],
        }

    monkeypatch.setattr("app.services.retrospective_service.background_tasks.submit", run_now)
    monkeypatch.setattr("app.services.retrospective_service.deepseek.request_json_completion", fake_json_completion)
    with SessionLocal() as db:
        _seed_active_plan(db)
        _seed_activity(db)
        db.commit()

    thread = create_home_thread(app_client)
    read_thread_stream(app_client, thread_id=thread["id"])

    with SessionLocal() as db:
        row = db.scalar(select(DailyRetrospective).where(DailyRetrospective.user_id == 42))
        update = db.scalar(select(ThreadEvent).where(ThreadEvent.event_name == "card.update"))
    card = _latest_card(SessionLocal)

    assert row.status == "active"
    assert update.payload["patch"]["payload"]["agent_summary"]["suggestion"] == "明天先复习错题。"
    assert card["state"] == "active"
    assert card["payload"]["segments"]["header"]["activity_count"] == 1
    assert card["payload"]["segments"]["evidence"]["concept_explained"]["turn_count"] == 1
    assert card["payload"]["agent_summary"]["affirmation"] == "完成 1 项学习活动。"
    assert card["payload"]["next_day_suggestions"] == ["复习错题", "做一组练习"]


def test_retrospective_llm_failure_uses_fallback(app_client, sqlite_engine, monkeypatch) -> None:
    from app.services.deepseek import DeepSeekError

    _, SessionLocal = sqlite_engine
    monkeypatch.setattr("app.services.retrospective_service._today_utc", lambda: TODAY)
    monkeypatch.setattr("app.services.retrospective_service.SessionLocal", SessionLocal)

    def run_now(factory):
        asyncio.run(factory())

    async def fail_json_completion(**_kwargs):
        raise DeepSeekError("timeout", "DeepSeek 请求超时")

    monkeypatch.setattr("app.services.retrospective_service.background_tasks.submit", run_now)
    monkeypatch.setattr("app.services.retrospective_service.deepseek.request_json_completion", fail_json_completion)
    with SessionLocal() as db:
        _seed_active_plan(db)
        _seed_activity(db)
        db.commit()

    thread = create_home_thread(app_client)
    read_thread_stream(app_client, thread_id=thread["id"])
    card = _latest_card(SessionLocal)

    assert card["state"] == "active"
    assert card["payload"]["summary_error"] == "DeepSeek 请求超时"
    assert "暂时无法生成个性化评价" in card["payload"]["agent_summary"]["issue"]


def test_retrospective_f5_does_not_duplicate_row_or_card(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr("app.services.retrospective_service._today_utc", lambda: TODAY)
    monkeypatch.setattr("app.services.retrospective_service.background_tasks.submit", lambda _factory: None)
    with SessionLocal() as db:
        _seed_active_plan(db)
        _seed_activity(db)
        db.commit()

    thread = create_home_thread(app_client)
    read_thread_stream(app_client, thread_id=thread["id"])
    read_thread_stream(app_client, thread_id=thread["id"])

    with SessionLocal() as db:
        row_count = db.scalar(select(func.count()).select_from(DailyRetrospective))
        card_count = sum(
            1
            for message in db.scalars(select(Message).where(Message.user_id == 42)).all()
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("card_type") == DAILY_RETROSPECTIVE_CARD_TYPE
        )
    assert row_count == 1
    assert card_count == 1


def test_retrospective_existing_pending_row_returns_none_without_error(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr("app.services.retrospective_service._today_utc", lambda: TODAY)
    with SessionLocal() as db:
        _seed_active_plan(db)
        _seed_activity(db)
        _seed_retrospective(db, status="pending")
        db.commit()

    with SessionLocal() as db:
        result = try_build_daily_retrospective(db, user_id=42, today=TODAY)
        row_count = db.scalar(select(func.count()).select_from(DailyRetrospective))

    assert result is None
    assert row_count == 1


def test_add_reflection_validates_and_keeps_card_active(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread = create_home_thread(app_client)
    with SessionLocal() as db:
        row = _seed_retrospective(db)
        db.commit()
        row_id = str(row.id)
    card = _emit_retrospective_card(SessionLocal, home_thread_id=thread["id"], row_id=row_id)

    response = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="add_reflection",
        payload={"text": "  昨天复习效率不错  "},
    )
    empty = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="add_reflection",
        payload={"text": " "},
    )

    assert response.status_code == 200
    assert empty.status_code == 422
    with SessionLocal() as db:
        row = db.scalar(select(DailyRetrospective).where(DailyRetrospective.id == UUID(row_id)))
    card = _latest_card(SessionLocal)
    assert row.user_reflection_text == "昨天复习效率不错"
    assert card["state"] == "active"
    assert card["payload"]["user_reflection_text"] == "昨天复习效率不错"


def test_skip_next_plan_completes_card_without_tasks(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread = create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_active_plan(db)
        row = _seed_retrospective(db)
        db.commit()
        row_id = str(row.id)
    card = _emit_retrospective_card(SessionLocal, home_thread_id=thread["id"], row_id=row_id)

    response = post_card_action(app_client, card_id=card["card_id"], action_id="skip_next_plan")

    assert response.status_code == 200
    with SessionLocal() as db:
        row = db.scalar(select(DailyRetrospective).where(DailyRetrospective.id == UUID(row_id)))
        task_count = db.scalar(select(func.count()).select_from(PlanTask))
    card = _latest_card(SessionLocal)
    assert row.status == "completed"
    assert task_count == 0
    assert card["state"] == "completed"
    assert card["actions"] == []


def test_retrospective_card_shows_pending_plan_candidates(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread = create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_active_plan(db)
        row = _seed_retrospective(db)
        candidate = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-retro-card",
                "section": "DS",
                "question_uids": ["q-retro-card"],
                "wrong_question_uids": ["q-retro-card"],
                "point_ids": ["408-DS-P1"],
                "title": "复习：线性表练习",
                "next_suggestion": "建议复习本次错题。",
            },
        )
        db.commit()
        row_id = str(row.id)
        candidate_id = str(candidate.id)

    card = _emit_retrospective_card(SessionLocal, home_thread_id=thread["id"], row_id=row_id)

    assert card["payload"]["plan_adjustment_candidates"][0]["candidate_id"] == candidate_id
    assert "adopt_plan_candidate" in [action["action_id"] for action in card["actions"]]
    assert "dismiss_plan_candidate" in [action["action_id"] for action in card["actions"]]


def test_plan_adjustment_center_sync_emits_patches_and_completes(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    create_home_thread(app_client)
    with SessionLocal() as db:
        candidate = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-center-sync",
                "section": "DS",
                "target_date": (TODAY + timedelta(days=1)).isoformat(),
                "question_uids": ["q-center-sync"],
                "wrong_question_uids": ["q-center-sync"],
                "point_ids": ["408-DS-P1"],
                "title": "复习：线性表练习",
                "next_suggestion": "建议复盘本次错题。",
            },
        )
        sync_plan_adjustment_card_on_home(db, user_id=42, apply_existing_patch=True)
        sync_plan_adjustment_card_on_home(db, user_id=42, apply_existing_patch=True)
        card_count = sum(
            1
            for message in db.scalars(select(Message).where(Message.user_id == 42)).all()
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("card_type") == PLAN_ADJUSTMENT_CARD_TYPE
        )
        dismiss_plan_candidate(db, user_id=42, candidate_id=str(candidate.id))
        sync_plan_adjustment_card_on_home(db, user_id=42, apply_existing_patch=True)
        db.commit()

    card = _latest_card(SessionLocal, card_type=PLAN_ADJUSTMENT_CARD_TYPE)
    assert card_count == 1
    assert card["state"] == "completed"
    assert card["payload"]["pending_count"] == 0
    assert card["payload"]["candidates"] == []


def test_plan_adjustment_center_actions_adopt_and_dismiss_candidates(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread = create_home_thread(app_client)
    with SessionLocal() as db:
        plan = _seed_active_plan(db)
        base_task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=TODAY,
            section="DS",
            task_type="practice",
            task_source="auto",
            point_ids=["408-DS-P1"],
            estimated_minutes=30,
            title="线性表练习",
            sort_order=1,
        )
        db.add(base_task)
        adopt_candidate = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-center-adopt",
                "section": "DS",
                "target_date": (TODAY + timedelta(days=1)).isoformat(),
                "question_uids": ["q-center-adopt"],
                "wrong_question_uids": ["q-center-adopt"],
                "point_ids": ["408-DS-P1"],
                "title": "复习：线性表练习",
            },
        )
        dismiss_candidate = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-center-dismiss",
                "section": "OS",
                "target_date": (TODAY + timedelta(days=1)).isoformat(),
                "question_uids": ["q-center-dismiss"],
                "wrong_question_uids": ["q-center-dismiss"],
                "point_ids": ["408-OS-P1"],
                "title": "复习：进程练习",
            },
        )
        home = db.scalar(select(Thread).where(Thread.id == UUID(str(thread["id"]))))
        emit_assistant_message(db, thread=home, content=[build_plan_card_from_plan(plan, [base_task])])
        sync_plan_adjustment_card_on_home(db, user_id=42, apply_existing_patch=True)
        db.commit()
        adopt_candidate_id = str(adopt_candidate.id)
        dismiss_candidate_id = str(dismiss_candidate.id)

    center_card = _latest_card(SessionLocal, card_type=PLAN_ADJUSTMENT_CARD_TYPE, state="active")
    adopt_response = post_card_action(
        app_client,
        card_id=center_card["card_id"],
        action_id="adopt_plan_candidate",
        payload={"candidate_id": adopt_candidate_id},
    )
    assert adopt_response.status_code == 200
    center_card = _latest_card(SessionLocal, card_type=PLAN_ADJUSTMENT_CARD_TYPE)
    assert [item["candidate_id"] for item in center_card["payload"]["candidates"]] == [dismiss_candidate_id]
    plan_card = _latest_card(SessionLocal, card_type=PLAN_CARD_TYPE)
    assert any(
        task["task_type"] == "review" and task["title"] == "复习：线性表练习"
        for task in plan_card["payload"]["tasks"]
    )

    dismiss_response = post_card_action(
        app_client,
        card_id=center_card["card_id"],
        action_id="dismiss_plan_candidate",
        payload={"candidate_id": dismiss_candidate_id},
    )
    assert dismiss_response.status_code == 200
    center_card = _latest_card(SessionLocal, card_type=PLAN_ADJUSTMENT_CARD_TYPE)
    assert center_card["state"] == "completed"
    assert center_card["actions"] == []

    with SessionLocal() as db:
        adopted = db.scalar(select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.id == UUID(adopt_candidate_id)))
        dismissed = db.scalar(
            select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.id == UUID(dismiss_candidate_id))
        )
        task = db.scalar(select(PlanTask).where(PlanTask.source == "plan_policy_low_practice_score"))

    assert adopted.status == "adopted"
    assert dismissed.status == "dismissed"
    assert task.ref_json["candidate_id"] == adopt_candidate_id


def test_retrospective_adopts_and_dismisses_plan_candidates(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread = create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_active_plan(db)
        row = _seed_retrospective(db)
        adopt_candidate = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-retro-adopt",
                "section": "DS",
                "question_uids": ["q-retro-adopt"],
                "wrong_question_uids": ["q-retro-adopt"],
                "point_ids": ["408-DS-P1"],
                "title": "复习：线性表练习",
            },
        )
        dismiss_candidate = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-retro-dismiss",
                "section": "OS",
                "question_uids": ["q-retro-dismiss"],
                "wrong_question_uids": ["q-retro-dismiss"],
                "point_ids": ["408-OS-P1"],
                "title": "复习：进程练习",
            },
        )
        db.commit()
        row_id = str(row.id)
        adopt_candidate_id = str(adopt_candidate.id)
        dismiss_candidate_id = str(dismiss_candidate.id)
    card = _emit_retrospective_card(SessionLocal, home_thread_id=thread["id"], row_id=row_id)

    adopt_response = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="adopt_plan_candidate",
        payload={"candidate_id": adopt_candidate_id},
    )
    assert adopt_response.status_code == 200
    patched_card = _latest_card(SessionLocal)
    assert [item["candidate_id"] for item in patched_card["payload"]["plan_adjustment_candidates"]] == [
        dismiss_candidate_id
    ]

    dismiss_response = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="dismiss_plan_candidate",
        payload={"candidate_id": dismiss_candidate_id},
    )
    assert dismiss_response.status_code == 200
    patched_card = _latest_card(SessionLocal)
    assert patched_card["payload"]["plan_adjustment_candidates"] == []
    assert "adopt_plan_candidate" not in [action["action_id"] for action in patched_card["actions"]]

    with SessionLocal() as db:
        adopted = db.scalar(select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.id == UUID(adopt_candidate_id)))
        dismissed = db.scalar(
            select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.id == UUID(dismiss_candidate_id))
        )
        task = db.scalar(select(PlanTask).where(PlanTask.source == "plan_policy_low_practice_score"))

    assert adopted.status == "adopted"
    assert dismissed.status == "dismissed"
    assert task.ref_json["candidate_id"] == adopt_candidate_id


def test_generate_next_day_plan_does_not_auto_adopt_plan_candidates(
    app_client,
    sqlite_engine,
    monkeypatch,
) -> None:
    from app.core.config import settings

    _, SessionLocal = sqlite_engine
    monkeypatch.setattr("app.services.retrospective_service._today_utc", lambda: TODAY)
    monkeypatch.setattr(settings, "agent_force_action_error", "daily_retrospective.next_day_plan")
    thread = create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_active_plan(db)
        row = _seed_retrospective(db)
        candidate = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-retro-generate",
                "section": "DS",
                "question_uids": ["q-retro-generate"],
                "wrong_question_uids": ["q-retro-generate"],
                "point_ids": ["408-DS-P1"],
                "title": "复习：线性表练习",
            },
        )
        db.commit()
        row_id = str(row.id)
        candidate_id = str(candidate.id)
    card = _emit_retrospective_card(SessionLocal, home_thread_id=thread["id"], row_id=row_id)

    response = post_card_action(app_client, card_id=card["card_id"], action_id="generate_next_day_plan")

    assert response.status_code == 200
    with SessionLocal() as db:
        candidate = db.scalar(select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.id == UUID(candidate_id)))
        candidate_task_count = db.scalar(
            select(func.count()).select_from(PlanTask).where(PlanTask.source == "plan_policy_low_practice_score")
        )

    assert candidate.status == "pending"
    assert candidate_task_count == 0


def test_generate_next_day_plan_rolls_unfinished_tasks_and_preserves_rollover_when_ai_fails(
    app_client,
    sqlite_engine,
    monkeypatch,
) -> None:
    from app.core.config import settings

    _, SessionLocal = sqlite_engine
    monkeypatch.setattr("app.services.retrospective_service._today_utc", lambda: TODAY)
    monkeypatch.setattr(settings, "agent_force_action_error", "daily_retrospective.next_day_plan")
    thread = create_home_thread(app_client)
    with SessionLocal() as db:
        plan = _seed_active_plan(db)
        missed_task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=YESTERDAY,
            section="DS",
            task_type="practice",
            task_source="auto",
            point_ids=["408-DS-P1"],
            estimated_minutes=30,
            title="线性表练习",
            sort_order=1,
        )
        capped_task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=YESTERDAY,
            section="OS",
            task_type="review",
            task_source="auto",
            point_ids=["408-OS-P1"],
            estimated_minutes=20,
            title="进程错题复习",
            sort_order=2,
            rolled_count=3,
        )
        db.add_all([missed_task, capped_task])
        row = _seed_retrospective(db)
        db.commit()
        row_id = str(row.id)
        missed_task_id = str(missed_task.id)
        capped_task_id = str(capped_task.id)
    card = _emit_retrospective_card(SessionLocal, home_thread_id=thread["id"], row_id=row_id)

    response = post_card_action(app_client, card_id=card["card_id"], action_id="generate_next_day_plan")

    assert response.status_code == 200
    body = response.json()
    assert body["result"]["next_plan_tasks_added"] == 1
    assert body["result"]["rolled_count"] == 1
    with SessionLocal() as db:
        row = db.scalar(select(DailyRetrospective).where(DailyRetrospective.id == UUID(row_id)))
        old_missed = db.scalar(select(PlanTask).where(PlanTask.id == UUID(missed_task_id)))
        old_capped = db.scalar(select(PlanTask).where(PlanTask.id == UUID(capped_task_id)))
        rollover = db.scalar(select(PlanTask).where(PlanTask.rolled_from_task_id == UUID(missed_task_id)))
    card = _latest_card(SessionLocal)

    assert row.status == "completed"
    assert row.next_plan_tasks_added == 1
    assert old_missed.rolled_to_date == TODAY + timedelta(days=1)
    assert old_capped.skipped_at is not None
    assert rollover.date == TODAY + timedelta(days=1)
    assert rollover.task_source == "rollover"
    assert rollover.rolled_count == 1
    assert card["state"] == "completed"
    assert card["payload"]["next_plan_summary"]["tasks_added"] == 1
