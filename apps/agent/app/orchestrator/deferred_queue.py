from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

from redis.exceptions import RedisError

from app.state.redis_client import SessionState, SessionStateError, get_session_state


LOGGER = logging.getLogger(__name__)


class DeferredQueueError(RuntimeError):
    pass


@dataclass(frozen=True)
class DrainReplayResult:
    drained_count: int
    replayed_count: int
    failed_count: int
    errors: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class DeferredQueue:
    session_state: SessionState

    def key(self, user_id: int) -> str:
        resolved_user_id = int(user_id)
        if resolved_user_id <= 0:
            raise ValueError("user_id must be positive")
        return f"{self.session_state.namespace}:deferred:{resolved_user_id}"

    def channel(self, user_id: int) -> str:
        resolved_user_id = int(user_id)
        if resolved_user_id <= 0:
            raise ValueError("user_id must be positive")
        return f"{self.session_state.namespace}:deferred_events:{resolved_user_id}"

    def enqueue(self, user_id: int, event: dict, *, reason: str | None = None) -> int:
        if not isinstance(event, dict):
            raise ValueError("event must be an object")
        payload = dict(event)
        payload["user_id"] = int(user_id)
        if reason:
            payload.setdefault("_deferred", {})["reason"] = reason
        try:
            depth = int(
                self.session_state.redis.rpush(
                    self.key(user_id),
                    json.dumps(payload, ensure_ascii=False, default=str),
                )
            )
        except RedisError as exc:
            raise DeferredQueueError("Failed to enqueue deferred event") from exc
        try:
            self.session_state.redis.publish(
                self.channel(user_id),
                json.dumps({"user_id": int(user_id), "depth": depth}, ensure_ascii=False),
            )
        except RedisError:
            LOGGER.warning("deferred_queue_publish_failed user_id=%s", user_id, exc_info=True)
        return depth

    def drain(self, user_id: int) -> list[dict]:
        key = self.key(user_id)
        try:
            with self.session_state.redis.pipeline(transaction=True) as pipe:
                pipe.lrange(key, 0, -1)
                pipe.delete(key)
                raw_items, _deleted = pipe.execute()
        except RedisError as exc:
            raise DeferredQueueError("Failed to drain deferred queue") from exc

        events = []
        for raw in raw_items:
            text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
            try:
                value = json.loads(text)
            except json.JSONDecodeError as exc:
                raise DeferredQueueError("Deferred event payload is not valid JSON") from exc
            if not isinstance(value, dict):
                raise DeferredQueueError("Deferred event payload must be an object")
            events.append(value)
        return events

    def depth(self, user_id: int) -> int:
        try:
            return int(self.session_state.redis.llen(self.key(user_id)))
        except RedisError as exc:
            raise DeferredQueueError("Failed to read deferred queue depth") from exc

    def stats(self, user_id: int) -> dict[str, Any]:
        key = self.key(user_id)
        return {
            "user_id": int(user_id),
            "key": key,
            "channel": self.channel(user_id),
            "depth": self.depth(user_id),
        }


def get_deferred_queue() -> DeferredQueue:
    return DeferredQueue(get_session_state())


def enqueue_deferred_event(user_id: int, event: dict, *, reason: str | None = None) -> int:
    return get_deferred_queue().enqueue(user_id, event, reason=reason)


def drain_deferred_queue(user_id: int) -> list[dict]:
    return get_deferred_queue().drain(user_id)


def deferred_queue_depth(user_id: int) -> int:
    return get_deferred_queue().depth(user_id)


def deferred_queue_stats(user_id: int) -> dict[str, Any]:
    return get_deferred_queue().stats(user_id)


def drain_deferred_events(user_id: int, *, graph_factory=None) -> DrainReplayResult:
    events = drain_deferred_queue(user_id)
    if graph_factory is None:
        from app.orchestrator.graph import build_agent_graph

        graph_factory = build_agent_graph

    graph = graph_factory()
    errors: list[dict[str, Any]] = []
    replayed_count = 0
    for index, event in enumerate(events):
        try:
            graph.invoke(event)
            replayed_count += 1
        except Exception as exc:
            LOGGER.exception("deferred_event_replay_failed user_id=%s index=%s", user_id, index)
            errors.append({"index": index, "error": type(exc).__name__, "message": str(exc)})
            continue
    return DrainReplayResult(
        drained_count=len(events),
        replayed_count=replayed_count,
        failed_count=len(errors),
        errors=errors,
    )


def release_immersion_and_drain_deferred(user_id: int, *, graph_factory=None) -> DrainReplayResult:
    try:
        get_session_state().clear_immersion_lock(user_id)
        return drain_deferred_events(user_id, graph_factory=graph_factory)
    except (DeferredQueueError, SessionStateError, RedisError) as exc:
        LOGGER.exception("deferred_drain_failed user_id=%s", user_id)
        return DrainReplayResult(
            drained_count=0,
            replayed_count=0,
            failed_count=1,
            errors=[{"index": None, "error": type(exc).__name__, "message": str(exc)}],
        )
