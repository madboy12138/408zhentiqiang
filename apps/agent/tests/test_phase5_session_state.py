from __future__ import annotations

import uuid

import pytest

from app.core.config import settings


@pytest.fixture()
def redis_session_state():
    pytest.importorskip("redis")
    from app.state.redis_client import SessionState, SessionStateError

    namespace = f"kaoyan-agent-tests:{uuid.uuid4()}"
    state = SessionState.from_url(
        settings.redis_url,
        namespace=namespace,
        immersion_lock_ttl_seconds=30,
    )
    try:
        state.ping()
    except SessionStateError as exc:
        pytest.skip(f"Redis is not available: {exc}")
    yield state
    for key in state.redis.scan_iter(f"{namespace}:*"):
        state.redis.delete(key)


def test_session_state_sets_reads_ttl_and_clears_immersion_lock(redis_session_state):
    from app.state.redis_client import ImmersionLock

    lock = redis_session_state.set_immersion_lock(
        ImmersionLock(
            user_id=42,
            card_id="question-card-1",
            thread_id="thread-1",
            card_type="question_card",
            reason="question_immersive",
            source="practice",
            metadata={"session_id": "practice-session-1"},
        ),
        ttl_seconds=20,
    )

    loaded = redis_session_state.get_immersion_lock(42)
    ttl = redis_session_state.immersion_lock_ttl(42)

    assert loaded == lock
    assert 0 < ttl <= 20
    assert redis_session_state.clear_immersion_lock(42) is True
    assert redis_session_state.get_immersion_lock(42) is None
    assert redis_session_state.immersion_lock_ttl(42) == -2


def test_session_state_rejects_invalid_user_and_ttl(redis_session_state):
    from app.state.redis_client import ImmersionLock

    with pytest.raises(ValueError, match="user_id"):
        redis_session_state.immersion_key(0)

    with pytest.raises(ValueError, match="ttl_seconds"):
        redis_session_state.set_immersion_lock(
            ImmersionLock(user_id=42, card_id="question-card-1"),
            ttl_seconds=0,
        )


def test_session_state_rejects_corrupt_immersion_lock_payload(redis_session_state):
    from app.state.redis_client import SessionStateError

    redis_session_state.redis.set(redis_session_state.immersion_key(42), b"{not-json", ex=20)

    with pytest.raises(SessionStateError, match="Invalid immersion lock payload"):
        redis_session_state.get_immersion_lock(42)
