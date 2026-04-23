from __future__ import annotations

from uuid import uuid4

from sqlalchemy import func, select

from app.core.config import settings
from app.models import IdempotencyKey, LearningActivity, Message, SelfAssessment, ThreadEvent
from tests.helpers import (
    auth_headers,
    create_thread_with_initial_stream,
    find_first_card,
    post_card_submit,
    seed_self_assessment_card,
    valid_self_assessment_payload,
)


def test_card_action_submit_writes_assessments_activity_card_patch_and_event(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread, _stream_text = create_thread_with_initial_stream(app_client)
    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    card = find_first_card(SessionLocal, card_type="self_assessment")

    response = post_card_submit(app_client, card_id=card["card_id"])

    assert response.status_code == 200
    body = response.json()
    assert body["card_id"] == card["card_id"]
    assert body["action_id"] == "submit"
    assert body["status"] == "ok"
    assert len(body["result"]["self_assessment_ids"]) == 4
    assert body["result"]["learning_activity_id"]

    with SessionLocal() as db:
        assessments = db.scalars(select(SelfAssessment).where(SelfAssessment.user_id == 42)).all()
        activities = db.scalars(select(LearningActivity).where(LearningActivity.user_id == 42)).all()
        messages = db.scalars(select(Message).where(Message.user_id == 42)).all()
        card_updates = db.scalars(
            select(ThreadEvent).where(ThreadEvent.event_name == "card.update").order_by(ThreadEvent.seq.asc())
        ).all()

    assert len(assessments) == 4
    assert {row.section: row.self_level for row in assessments} == {
        "DS": "basic",
        "CO": "intermediate",
        "OS": "basic",
        "CN": "advanced",
    }
    assert {row.section: row.notes for row in assessments}["CO"] is None
    assert len(activities) == 1
    assert activities[0].type == "self_assessment"
    assert activities[0].ref_type == "self_assessment"
    # v2.3 E2: onboarding_welcome 已下线，self_assessment.submit 不再追加 follow_up_card_type_patches，
    # 仅保留 self_assessment 自身的 state→completed 这一条 card.update。
    assert len(card_updates) == 1
    assert card_updates[0].payload["patch"]["state"] == "completed"

    patched_cards = [
        part
        for message in messages
        for part in (message.content or [])
        if isinstance(part, dict) and part.get("card_id") == card["card_id"]
    ]
    assert patched_cards[0]["state"] == "completed"
    assert patched_cards[0]["actions"] == []


def test_card_action_rejects_missing_card_unknown_action_and_completed_card(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread, _stream_text = create_thread_with_initial_stream(app_client)
    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    card = find_first_card(SessionLocal, card_type="self_assessment")

    missing_response = app_client.post(
        "/api/v1/cards/action",
        json={
            "card_id": str(uuid4()),
            "action_id": "submit",
            "payload": valid_self_assessment_payload(),
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )
    assert missing_response.status_code == 404
    assert missing_response.json()["detail"]["code"] == "card_not_found"

    unknown_response = app_client.post(
        "/api/v1/cards/action",
        json={
            "card_id": card["card_id"],
            "action_id": "dismiss",
            "payload": valid_self_assessment_payload(),
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )
    assert unknown_response.status_code == 422
    assert unknown_response.json()["detail"]["code"] == "unknown_action"

    submit_response = post_card_submit(app_client, card_id=card["card_id"])
    assert submit_response.status_code == 200

    completed_response = post_card_submit(app_client, card_id=card["card_id"])
    assert completed_response.status_code == 409
    assert completed_response.json()["detail"]["code"] == "card_state_invalid"


def test_card_action_rejects_invalid_schema_with_field_path(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread, _stream_text = create_thread_with_initial_stream(app_client)
    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    card = find_first_card(SessionLocal, card_type="self_assessment")
    payload = valid_self_assessment_payload()
    payload["entries"]["OS"]["level"] = "foo"

    response = post_card_submit(app_client, card_id=card["card_id"], payload=payload)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "schema_invalid"
    assert response.json()["detail"]["field"] == "entries.OS.level"

    with SessionLocal() as db:
        count = db.scalar(select(func.count()).select_from(SelfAssessment).where(SelfAssessment.user_id == 42))
    assert count == 0


def test_card_action_forced_server_error_rolls_back_business_writes_and_idempotency(
    app_client,
    sqlite_engine,
    monkeypatch,
) -> None:
    _, SessionLocal = sqlite_engine
    thread, _stream_text = create_thread_with_initial_stream(app_client)
    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    card = find_first_card(SessionLocal, card_type="self_assessment")
    monkeypatch.setattr(settings, "agent_force_action_error", "self_assessment.submit")

    response = post_card_submit(app_client, card_id=card["card_id"])

    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "server_error"
    with SessionLocal() as db:
        assessment_count = db.scalar(select(func.count()).select_from(SelfAssessment).where(SelfAssessment.user_id == 42))
        activity_count = db.scalar(select(func.count()).select_from(LearningActivity).where(LearningActivity.user_id == 42))
        idempotency_count = db.scalar(select(func.count()).select_from(IdempotencyKey))
    assert assessment_count == 0
    assert activity_count == 0
    assert idempotency_count == 0
