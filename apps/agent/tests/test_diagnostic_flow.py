from __future__ import annotations

import asyncio
from datetime import date, timedelta

from sqlalchemy import func, select

from app.models import DiagnosticAnswer, DiagnosticTest, PlanGeneration, StudyPlan, UserKnowledgeState
from app.services.plan import GeneratedPlanTask, PlanGenerationOutcome
from tests.helpers import (
    create_thread_with_initial_stream,
    find_first_card,
    post_card_action,
    post_card_submit,
    seed_self_assessment_card,
)


def _successful_plan_outcome() -> PlanGenerationOutcome:
    valid_from = date.today()
    sections = ("DS", "CO", "OS", "CN")
    tasks = [
        GeneratedPlanTask(
            date=valid_from + timedelta(days=index % 7),
            section=sections[index % len(sections)],
            task_type="practice",
            title=f"计划任务 {index + 1}",
            estimated_minutes=60,
            point_ids=[f"{sections[index % len(sections)].lower()}.demo.point"],
            narrative="完成一组基础练习。",
        )
        for index in range(7)
    ]
    return PlanGenerationOutcome(
        status="succeeded",
        rationale="根据诊断结果生成本周计划。",
        tasks=tasks,
        request_json={
            "prompt_version": "1.0",
            "model": "deepseek-v4-pro",
            "valid_from": valid_from.isoformat(),
            "valid_to": (valid_from + timedelta(days=6)).isoformat(),
            "context": {},
        },
        response_json={"rationale": "根据诊断结果生成本周计划。", "tasks": [task.model_dump(mode="json") for task in tasks]},
    )


def _diagnostic_payload(card: dict, *, selected: str = "A") -> dict:
    return {
        "diagnostic_test_id": card["payload"]["diagnostic_test_id"],
        "answers": [
            {
                "question_uid": question["question_uid"],
                "selected": selected,
                "time_spent_ms": 1000,
            }
            for question in card["payload"]["questions"]
        ],
    }


def test_diagnostic_submit_writes_answers_mastery_plan_shell_and_events(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr("app.services.plan.orchestrator.background_tasks.submit", lambda _factory: None)
    thread, _stream_text = create_thread_with_initial_stream(app_client)
    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    self_card = find_first_card(SessionLocal, card_type="self_assessment")
    assert post_card_submit(app_client, card_id=self_card["card_id"]).status_code == 200
    diagnostic_card = find_first_card(SessionLocal, card_type="diagnostic_test")

    response = post_card_action(
        app_client,
        card_id=diagnostic_card["card_id"],
        action_id="submit",
        payload=_diagnostic_payload(diagnostic_card),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["result"]["diagnostic_test_id"] == diagnostic_card["payload"]["diagnostic_test_id"]

    with SessionLocal() as db:
        test = db.scalar(select(DiagnosticTest).where(DiagnosticTest.user_id == 42))
        answer_count = db.scalar(select(func.count()).select_from(DiagnosticAnswer))
        mastery_count = db.scalar(select(func.count()).select_from(UserKnowledgeState))
        generation_count = db.scalar(select(func.count()).select_from(PlanGeneration))
        plan_card = find_first_card(SessionLocal, card_type="plan_card")

    assert test.completed_at is not None
    assert answer_count == 8
    assert mastery_count == 8
    assert generation_count == 1
    assert plan_card["state"] == "pending"


def test_diagnostic_submit_rejects_wrong_answer_count(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread, _stream_text = create_thread_with_initial_stream(app_client)
    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    self_card = find_first_card(SessionLocal, card_type="self_assessment")
    assert post_card_submit(app_client, card_id=self_card["card_id"]).status_code == 200
    diagnostic_card = find_first_card(SessionLocal, card_type="diagnostic_test")
    payload = _diagnostic_payload(diagnostic_card)
    payload["answers"] = payload["answers"][:-1]

    response = post_card_action(
        app_client,
        card_id=diagnostic_card["card_id"],
        action_id="submit",
        payload=payload,
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "schema_invalid"


def test_plan_regenerate_during_pending_returns_llm_unavailable(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr("app.services.plan.orchestrator.background_tasks.submit", lambda _factory: None)
    thread, _stream_text = create_thread_with_initial_stream(app_client)
    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    self_card = find_first_card(SessionLocal, card_type="self_assessment")
    assert post_card_submit(app_client, card_id=self_card["card_id"]).status_code == 200
    diagnostic_card = find_first_card(SessionLocal, card_type="diagnostic_test")
    assert (
        post_card_action(
            app_client,
            card_id=diagnostic_card["card_id"],
            action_id="submit",
            payload=_diagnostic_payload(diagnostic_card),
        ).status_code
        == 200
    )
    plan_card = find_first_card(SessionLocal, card_type="plan_card")

    response = post_card_action(app_client, card_id=plan_card["card_id"], action_id="regenerate")

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "llm_unavailable"


def test_plan_regenerate_pending_patch_clears_previous_plan_payload(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    submit_calls = 0

    async def _fake_generate_plan_preview(**_kwargs):
        return _successful_plan_outcome()

    def _submit_once_then_hold(factory):
        nonlocal submit_calls
        submit_calls += 1
        if submit_calls == 1:
            asyncio.run(factory())

    monkeypatch.setattr("app.services.plan.orchestrator.SessionLocal", SessionLocal)
    monkeypatch.setattr("app.services.plan.orchestrator.generate_plan_preview", _fake_generate_plan_preview)
    monkeypatch.setattr("app.services.plan.orchestrator.background_tasks.submit", _submit_once_then_hold)

    thread, _stream_text = create_thread_with_initial_stream(app_client)
    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    self_card = find_first_card(SessionLocal, card_type="self_assessment")
    assert post_card_submit(app_client, card_id=self_card["card_id"]).status_code == 200
    diagnostic_card = find_first_card(SessionLocal, card_type="diagnostic_test")
    assert (
        post_card_action(
            app_client,
            card_id=diagnostic_card["card_id"],
            action_id="submit",
            payload=_diagnostic_payload(diagnostic_card),
        ).status_code
        == 200
    )
    active_plan_card = find_first_card(SessionLocal, card_type="plan_card")
    assert active_plan_card["state"] == "active"
    assert active_plan_card["payload"]["plan_id"]
    assert active_plan_card["payload"]["valid_from"]
    assert active_plan_card["payload"]["valid_to"]

    response = post_card_action(app_client, card_id=active_plan_card["card_id"], action_id="regenerate")

    assert response.status_code == 200
    pending_plan_card = find_first_card(SessionLocal, card_type="plan_card")
    assert pending_plan_card["state"] == "pending"
    assert pending_plan_card["payload"]["plan_id"] is None
    assert pending_plan_card["payload"]["valid_from"] is None
    assert pending_plan_card["payload"]["valid_to"] is None


def test_plan_persistence_records_previous_active_plan_in_context(
    app_client, sqlite_engine, monkeypatch
) -> None:
    """When a prior active StudyPlan exists, a newly persisted plan's
    generation_context_json records previous_plan_id so the plan_card's
    CardOrigin breadcrumb can link to the predecessor."""
    _, SessionLocal = sqlite_engine

    async def _fake_generate_plan_preview(**_kwargs):
        return _successful_plan_outcome()

    def _submit_inline(factory):
        asyncio.run(factory())

    monkeypatch.setattr("app.services.plan.orchestrator.SessionLocal", SessionLocal)
    monkeypatch.setattr("app.services.plan.orchestrator.generate_plan_preview", _fake_generate_plan_preview)
    monkeypatch.setattr("app.services.plan.orchestrator.background_tasks.submit", _submit_inline)

    thread, _ = create_thread_with_initial_stream(app_client)

    # Seed a prior active StudyPlan to simulate a previously adopted plan.
    previous_from = date.today() - timedelta(days=30)
    previous_to = previous_from + timedelta(days=6)
    with SessionLocal() as db:
        prior_plan = StudyPlan(
            user_id=42,
            valid_from=previous_from,
            valid_to=previous_to,
            is_active=True,
            generation_context_json={"rationale": "上一版本周计划"},
        )
        db.add(prior_plan)
        db.commit()
        prior_plan_id = str(prior_plan.id)

    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    self_card = find_first_card(SessionLocal, card_type="self_assessment")
    assert post_card_submit(app_client, card_id=self_card["card_id"]).status_code == 200
    diagnostic_card = find_first_card(SessionLocal, card_type="diagnostic_test")
    assert (
        post_card_action(
            app_client,
            card_id=diagnostic_card["card_id"],
            action_id="submit",
            payload=_diagnostic_payload(diagnostic_card),
        ).status_code
        == 200
    )

    # Second plan (generated from diagnostic) must record previous_plan_id in its context.
    with SessionLocal() as db:
        new_plan = db.scalar(
            select(StudyPlan)
            .where(StudyPlan.user_id == 42, StudyPlan.is_active.is_(False))
            .order_by(StudyPlan.generated_at.desc())
        )
    assert new_plan is not None
    context = new_plan.generation_context_json or {}
    assert context.get("previous_plan_id") == prior_plan_id
    assert context.get("diagnostic_test_id"), "diagnostic_test_id should be captured in context"

    # The active plan_card breadcrumb should point to the prior plan via study_plan ref.
    plan_card = find_first_card(SessionLocal, card_type="plan_card")
    origin = plan_card.get("origin") or {}
    ref_types = {ref["ref_type"] for ref in origin.get("refs", [])}
    assert "study_plan" in ref_types, f"expected study_plan ref, got refs={origin.get('refs')}"
    study_plan_ref = next(ref for ref in origin["refs"] if ref["ref_type"] == "study_plan")
    assert study_plan_ref["ref_id"] == prior_plan_id
