from __future__ import annotations

import datetime as dt
from uuid import UUID, uuid4

from jose import jwt
from sqlalchemy import select

from app.core.config import settings
from app.models import Message, Thread
from app.services.thread_events import emit_assistant_message


def patch_inline_session_local(monkeypatch, session_local) -> None:
    """Patch SessionLocal across every inline-service module that looks it up.

    inline_service.py, services/inline/events.py and services/inline/tool_runner.py each
    hold their own SessionLocal binding; tests that mock the DB need all of them patched
    for background turns to land in the test session.
    """
    from app.services import inline_service
    from app.services.inline import events as inline_events
    from app.services.inline import tool_runner as inline_tool_runner

    monkeypatch.setattr(inline_service, "SessionLocal", session_local)
    monkeypatch.setattr(inline_events, "SessionLocal", session_local)
    monkeypatch.setattr(inline_tool_runner, "SessionLocal", session_local)


def make_token(account: str) -> str:
    now = dt.datetime.now(dt.UTC)
    payload = {
        "sub": account,
        "type": "access",
        "iat": now,
        "exp": now + dt.timedelta(minutes=5),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def auth_headers(account: str = "agent_user") -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(account)}"}


def create_home_thread(app_client, *, account: str = "agent_user") -> dict:
    response = app_client.post("/api/v1/threads", json={"kind": "home"}, headers=auth_headers(account))
    assert response.status_code == 200
    return response.json()


def read_thread_stream(
    app_client,
    *,
    thread_id: str,
    account: str = "agent_user",
    last_event_id: str | None = None,
) -> str:
    headers = auth_headers(account)
    if last_event_id:
        headers["Last-Event-ID"] = last_event_id

    with app_client.stream("GET", f"/api/v1/threads/{thread_id}/stream", headers=headers) as response:
        assert response.status_code == 200
        return "".join(response.iter_text())


def create_thread_with_initial_stream(app_client, *, account: str = "agent_user") -> tuple[dict, str]:
    thread = create_home_thread(app_client, account=account)
    stream_text = read_thread_stream(app_client, thread_id=thread["id"], account=account)
    return thread, stream_text


def find_first_card(SessionLocal, *, user_id: int = 42, card_type: str | None = None) -> dict:
    with SessionLocal() as db:
        messages = db.scalars(select(Message).where(Message.user_id == user_id).order_by(Message.created_at.asc())).all()
        for message in messages:
            for part in message.content or []:
                if isinstance(part, dict) and part.get("type") == "card":
                    if card_type and part.get("card_type") != card_type:
                        continue
                    return part
    raise AssertionError("card not found")


def seed_self_assessment_card(SessionLocal, *, home_thread_id: str, user_id: int = 42) -> dict:
    from app.services.thread_service import _build_self_assessment_card

    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == UUID(home_thread_id), Thread.user_id == user_id))
        card = _build_self_assessment_card(db, user_id=user_id)
        emit_assistant_message(db, thread=thread, content=[card])
        db.commit()
        return card


def valid_self_assessment_payload() -> dict:
    return {
        "entries": {
            "DS": {"level": "basic", "notes": "链表不熟"},
            "CO": {"level": "intermediate", "notes": " "},
            "OS": {"level": "basic"},
            "CN": {"level": "advanced", "notes": "本科学过"},
        }
    }


def post_card_submit(
    app_client,
    *,
    card_id: str,
    account: str = "agent_user",
    payload: dict | None = None,
    idempotency_key=None,
):
    return app_client.post(
        "/api/v1/cards/action",
        json={
            "card_id": card_id,
            "action_id": "submit",
            "payload": payload or valid_self_assessment_payload(),
            "idempotency_key": str(idempotency_key or uuid4()),
        },
        headers=auth_headers(account),
    )


def post_card_action(
    app_client,
    *,
    card_id: str,
    action_id: str,
    account: str = "agent_user",
    payload: dict | None = None,
    idempotency_key=None,
):
    return app_client.post(
        "/api/v1/cards/action",
        json={
            "card_id": card_id,
            "action_id": action_id,
            "payload": payload or {},
            "idempotency_key": str(idempotency_key or uuid4()),
        },
        headers=auth_headers(account),
    )
