from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from jose import jwt

from app.core.config import settings
from app.models import Message, Thread, ThreadEvent


def _make_token(account: str) -> str:
    import datetime as dt

    now = dt.datetime.now(dt.UTC)
    payload = {
        "sub": account,
        "type": "access",
        "iat": now,
        "exp": now + dt.timedelta(minutes=5),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def _auth_headers(account: str = "agent_user") -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(account)}"}


def test_create_home_thread_is_idempotent(app_client) -> None:
    response1 = app_client.post("/api/v1/threads", json={"kind": "home", "client": "web"}, headers=_auth_headers())
    response2 = app_client.post("/api/v1/threads", json={"kind": "home", "client": "web"}, headers=_auth_headers())

    assert response1.status_code == 200
    assert response2.status_code == 200
    assert response1.json()["id"] == response2.json()["id"]
    assert response1.json()["kind"] == "home"
    assert response1.json()["user_id"] == 42


def test_create_home_thread_handles_concurrent_requests(app_client) -> None:
    def _call() -> dict:
        response = app_client.post("/api/v1/threads", json={"kind": "home"}, headers=_auth_headers())
        assert response.status_code == 200
        return response.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        result1, result2 = list(pool.map(lambda _: _call(), range(2)))

    assert result1["id"] == result2["id"]


def test_stream_replays_and_creates_initial_messages_once(app_client) -> None:
    thread_response = app_client.post("/api/v1/threads", json={"kind": "home"}, headers=_auth_headers())
    thread_id = thread_response.json()["id"]

    with app_client.stream(
        "GET",
        f"/api/v1/threads/{thread_id}/stream",
        headers=_auth_headers(),
    ) as response:
        assert response.status_code == 200
        iterator = response.iter_text()
        chunks = []
        # v2.3 E2: onboarding_welcome 卡片下线后，初始 home 流剩 WELCOME_TEXT + self_assessment = 6 个事件。
        for _ in range(6):
            chunks.append(next(iterator))
            joined = "".join(chunks)
            if joined.count("event:") >= 6:
                break
        first = "".join(chunks)

    assert "event: message.start" in first
    assert "event: content.delta" in first
    assert "event: message.end" in first
    assert "欢迎使用 408 备考 Agent" in first
    assert '"role":"assistant"' in first
    assert '"type":"text"' in first
    assert '"type":"card"' in first
    assert '"card_type":"self_assessment"' in first
    assert '"state":"active"' in first
    assert '"stop_reason":"complete"' in first

    with app_client.stream(
        "GET",
        f"/api/v1/threads/{thread_id}/stream",
        headers=_auth_headers(),
    ) as response:
        assert response.status_code == 200
        iterator = response.iter_text()
        chunks = []
        # v2.3 E2: onboarding_welcome 卡片下线后，初始 home 流剩 6 个事件。
        for _ in range(6):
            chunks.append(next(iterator))
            if "".join(chunks).count("event:") >= 6:
                break
        first = "".join(chunks)

    assert "event: message.start" in first
    assert "欢迎使用 408 备考 Agent" in first
    assert "id: 7" not in first


def test_stream_hydrates_missing_message_start_role_from_message_row(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread_id = uuid4()
    message_id = uuid4()
    with SessionLocal() as db:
        thread = Thread(id=thread_id, user_id=42, kind="home", parent_thread_id=None, title=None, last_event_seq=3)
        message = Message(
            id=message_id,
            thread_id=thread_id,
            user_id=42,
            role="user",
            content=[{"type": "text", "text": "我今天有什么计划"}],
            meta={},
        )
        db.add(thread)
        db.flush()
        db.add(message)
        db.flush()
        db.add(
            ThreadEvent(
                thread_id=thread_id,
                seq=1,
                message_id=message_id,
                event_name="message.start",
                payload={"message_id": str(message_id)},
            )
        )
        db.add(
            ThreadEvent(
                thread_id=thread_id,
                seq=2,
                message_id=message_id,
                event_name="content.delta",
                payload={"message_id": str(message_id), "index": 0, "type": "text", "text_delta": "我今天有什么计划"},
            )
        )
        db.add(
            ThreadEvent(
                thread_id=thread_id,
                seq=3,
                message_id=message_id,
                event_name="message.end",
                payload={"message_id": str(message_id), "stop_reason": "complete"},
            )
        )
        db.commit()

    response = app_client.get(f"/api/v1/threads/{thread_id}/stream", headers=_auth_headers())

    assert response.status_code == 200
    assert f'data: {{"message_id":"{message_id}","role":"user"}}' in response.text
    assert "我今天有什么计划" in response.text


def test_stream_404_for_other_user(app_client) -> None:
    response = app_client.post("/api/v1/threads", json={"kind": "home"}, headers=_auth_headers())
    thread_id = response.json()["id"]

    other_headers = _auth_headers("other_user")
    stream_response = app_client.get(f"/api/v1/threads/{thread_id}/stream", headers=other_headers)
    assert stream_response.status_code == 404


def test_stream_rejects_query_token(app_client) -> None:
    response = app_client.post("/api/v1/threads", json={"kind": "home"}, headers=_auth_headers())
    thread_id = response.json()["id"]
    token = _make_token("agent_user")
    stream_response = app_client.get(f"/api/v1/threads/{thread_id}/stream?token={token}")
    assert stream_response.status_code == 401
    assert stream_response.json()["detail"]["code"] == "missing_token"
