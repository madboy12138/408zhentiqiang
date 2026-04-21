from __future__ import annotations

import datetime as dt

from jose import jwt

from app.core.config import settings


def _make_token(*, account: str, token_type: str = "access", expired: bool = False) -> str:
    now = dt.datetime.now(dt.UTC)
    payload = {
        "sub": account,
        "type": token_type,
        "iat": now,
        "exp": now - dt.timedelta(seconds=1) if expired else now + dt.timedelta(minutes=5),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def test_me_requires_authorization_header(app_client) -> None:
    response = app_client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "missing_token"


def test_me_ignores_query_token(app_client) -> None:
    token = _make_token(account="agent_user")
    response = app_client.get(f"/api/v1/me?token={token}")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "missing_token"


def test_me_returns_current_user(app_client) -> None:
    token = _make_token(account="agent_user")
    response = app_client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json() == {
        "user_id": 42,
        "account": "agent_user",
        "email": "agent@example.com",
    }


def test_me_rejects_wrong_token_type(app_client) -> None:
    token = _make_token(account="agent_user", token_type="refresh")
    response = app_client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "wrong_token_type"


def test_me_rejects_expired_token(app_client) -> None:
    token = _make_token(account="agent_user", expired=True)
    response = app_client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "token_expired"


def test_me_rejects_bad_signature(app_client) -> None:
    now = dt.datetime.now(dt.UTC)
    token = jwt.encode(
        {
            "sub": "agent_user",
            "type": "access",
            "iat": now,
            "exp": now + dt.timedelta(minutes=5),
        },
        "wrong-secret",
        algorithm=settings.jwt_algorithm,
    )
    response = app_client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "invalid_token"
