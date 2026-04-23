from __future__ import annotations

from uuid import uuid4

from sqlalchemy import func, select

from app.models import IdempotencyKey, LearningActivity, ThreadEvent
from app.services.card_service import cleanup_expired_idempotency_keys
from tests.helpers import create_thread_with_initial_stream, find_first_card, post_card_submit, seed_self_assessment_card


def test_card_action_reuses_cached_idempotency_response_without_duplicate_writes(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread, _stream_text = create_thread_with_initial_stream(app_client)
    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    card = find_first_card(SessionLocal, card_type="self_assessment")
    idempotency_key = uuid4()

    first = post_card_submit(app_client, card_id=card["card_id"], idempotency_key=idempotency_key)
    second = post_card_submit(app_client, card_id=card["card_id"], idempotency_key=idempotency_key)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json() == first.json()

    with SessionLocal() as db:
        activity_count = db.scalar(select(func.count()).select_from(LearningActivity).where(LearningActivity.user_id == 42))
        update_count = db.scalar(select(func.count()).select_from(ThreadEvent).where(ThreadEvent.event_name == "card.update"))
        key_count = db.scalar(select(func.count()).select_from(IdempotencyKey))
    assert activity_count == 1
    # v2.3 E2: onboarding_welcome 已下线，self_assessment.submit 仅产生 1 条 card.update。
    assert update_count == 1
    assert key_count == 1


def test_card_action_rejects_cross_user_idempotency_key_reuse(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread, _stream_text = create_thread_with_initial_stream(app_client)
    seed_self_assessment_card(SessionLocal, home_thread_id=thread["id"])
    first_card = find_first_card(SessionLocal, user_id=42, card_type="self_assessment")
    idempotency_key = uuid4()
    first = post_card_submit(app_client, card_id=first_card["card_id"], idempotency_key=idempotency_key)
    assert first.status_code == 200

    other_thread, _other_stream_text = create_thread_with_initial_stream(app_client, account="other_user")
    seed_self_assessment_card(SessionLocal, home_thread_id=other_thread["id"], user_id=7)
    other_card = find_first_card(SessionLocal, user_id=7, card_type="self_assessment")
    response = post_card_submit(
        app_client,
        card_id=other_card["card_id"],
        account="other_user",
        idempotency_key=idempotency_key,
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "idempotency_key_user_mismatch"


def test_startup_idempotency_cleanup_skips_when_table_is_missing(sqlite_engine) -> None:
    engine, SessionLocal = sqlite_engine
    IdempotencyKey.__table__.drop(bind=engine)

    with SessionLocal() as db:
        cleanup_expired_idempotency_keys(db)

    assert True
