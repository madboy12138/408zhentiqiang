from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.core.config import AGENT_DEFAULT_TASK, llm_task_model, settings
from app.models import PlanGeneration, SelfAssessment, StudyPlan
from app.services import background_tasks
from app.services.onboarding_service import derive_onboarding_stage
from tests.helpers import auth_headers, create_home_thread


def _stub_background(monkeypatch) -> None:
    monkeypatch.setattr(background_tasks, "submit", lambda _factory: None)


def _seed_full_self_assessment(db, *, user_id: int = 42) -> None:
    for section in SECTIONS:
        db.add(
            SelfAssessment(
                user_id=user_id,
                exam_code=SELF_ASSESSMENT_EXAM_CODE,
                section=section,
                self_level="basic",
            )
        )
    db.flush()


def test_skip_to_plan_path_c_returns_low_confidence(app_client, sqlite_engine, monkeypatch) -> None:
    _stub_background(monkeypatch)
    create_home_thread(app_client)

    response = app_client.post("/api/v1/onboarding/skip-to-plan", headers=auth_headers())

    assert response.status_code == 200
    body = response.json()
    card = body["plan_card"]
    assert card["card_type"] == "plan_card"
    assert card["state"] == "pending"
    assert card["payload"]["confidence_level"] == "low"
    assert card["payload"]["diagnostic_test_id"] is None
    assert card["meta"]["is_first_plan"] is True


def test_skip_to_plan_path_b_returns_medium_confidence(app_client, sqlite_engine, monkeypatch) -> None:
    _stub_background(monkeypatch)
    _, SessionLocal = sqlite_engine
    create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_full_self_assessment(db)
        db.commit()

    response = app_client.post("/api/v1/onboarding/skip-to-plan", headers=auth_headers())

    assert response.status_code == 200
    assert response.json()["plan_card"]["payload"]["confidence_level"] == "medium"


def test_skip_to_plan_rejects_when_plan_already_active(app_client, sqlite_engine, monkeypatch) -> None:
    _stub_background(monkeypatch)
    _, SessionLocal = sqlite_engine
    create_home_thread(app_client)
    with SessionLocal() as db:
        db.add(
            StudyPlan(
                user_id=42,
                valid_from=date.today(),
                valid_to=date.today() + timedelta(days=6),
                is_active=True,
            )
        )
        db.commit()

    response = app_client.post("/api/v1/onboarding/skip-to-plan", headers=auth_headers())
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "plan_already_active"


def test_skip_to_plan_rejects_when_generation_in_flight(app_client, sqlite_engine, monkeypatch) -> None:
    _stub_background(monkeypatch)
    _, SessionLocal = sqlite_engine
    create_home_thread(app_client)
    with SessionLocal() as db:
        db.add(
            PlanGeneration(
                user_id=42,
                diagnostic_test_id=None,
                status="pending",
                model=llm_task_model(AGENT_DEFAULT_TASK),
                prompt_version=settings.llm_plan_prompt_version,
                started_at=datetime.now(UTC),
            )
        )
        db.commit()

    response = app_client.post("/api/v1/onboarding/skip-to-plan", headers=auth_headers())
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "llm_unavailable"


def test_skip_to_plan_requires_home_thread(app_client, monkeypatch) -> None:
    _stub_background(monkeypatch)
    response = app_client.post("/api/v1/onboarding/skip-to-plan", headers=auth_headers())
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "home_thread_not_found"


def test_skip_to_plan_emits_card_into_home_thread(app_client, sqlite_engine, monkeypatch) -> None:
    _stub_background(monkeypatch)
    _, SessionLocal = sqlite_engine
    thread = create_home_thread(app_client)

    response = app_client.post("/api/v1/onboarding/skip-to-plan", headers=auth_headers())
    assert response.status_code == 200
    card_id = response.json()["plan_card"]["card_id"]

    from app.models import Message

    with SessionLocal() as db:
        messages = db.query(Message).filter(Message.thread_id == UUID(thread["id"])).all()
        card_ids = [
            part.get("card_id")
            for message in messages
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("type") == "card"
        ]
        assert card_id in card_ids


def test_derive_onboarding_stage_detects_skip_via_plan_generation(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        db.add(
            PlanGeneration(
                user_id=42,
                diagnostic_test_id=None,
                status="pending",
                model=llm_task_model(AGENT_DEFAULT_TASK),
                prompt_version=settings.llm_plan_prompt_version,
                started_at=datetime.now(UTC),
            )
        )
        db.flush()
        stage = derive_onboarding_stage(db, user_id=42)
        assert stage.name == "plan"
        assert stage.has_diagnostic_completed is False
        assert stage.has_self_assessment is False
