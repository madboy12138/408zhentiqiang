from __future__ import annotations

import json
import queue
import threading
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exam_session_state import resolve_exam_session_states
from app.core.config import settings
from app.models import ExamSession
from app.services.exam_serializers import now_utc
from app.services.exam_stats import build_session_metric_map


@dataclass
class _StreamEvent:
    event: str
    data: dict[str, Any]


class _ExamStreamBroker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: dict[tuple[str, int, str], set[queue.Queue[_StreamEvent]]] = {}

    def subscribe(self, *, channel: str, user_id: int, target: str) -> queue.Queue[_StreamEvent]:
        subscriber: queue.Queue[_StreamEvent] = queue.Queue(maxsize=32)
        key = (channel, int(user_id), str(target))
        with self._lock:
            self._subscribers.setdefault(key, set()).add(subscriber)
        return subscriber

    def unsubscribe(self, *, channel: str, user_id: int, target: str, subscriber: queue.Queue[_StreamEvent]) -> None:
        key = (channel, int(user_id), str(target))
        with self._lock:
            subscribers = self._subscribers.get(key)
            if not subscribers:
                return
            subscribers.discard(subscriber)
            if not subscribers:
                self._subscribers.pop(key, None)

    def publish(self, *, channel: str, user_id: int, target: str, event: str, data: dict[str, Any]) -> None:
        key = (channel, int(user_id), str(target))
        payload = _StreamEvent(event=event, data=data)
        with self._lock:
            subscribers = list(self._subscribers.get(key) or [])

        for subscriber in subscribers:
            try:
                subscriber.put_nowait(payload)
            except queue.Full:
                try:
                    subscriber.get_nowait()
                except queue.Empty:
                    pass
                try:
                    subscriber.put_nowait(payload)
                except queue.Full:
                    continue


_broker = _ExamStreamBroker()


def _format_sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def build_exam_stream_target(*, channel: str, session_id: int | None = None, year: int | None = None, exam_code: str | None = None) -> str:
    if channel == "session_result":
        return str(int(session_id or 0))
    return f"{str(exam_code or '').strip()}:{int(year or 0)}"


def stream_exam_events(
    *,
    channel: str,
    user_id: int,
    session_id: int | None = None,
    year: int | None = None,
    exam_code: str | None = None,
):
    target = build_exam_stream_target(channel=channel, session_id=session_id, year=year, exam_code=exam_code)
    subscriber = _broker.subscribe(channel=channel, user_id=user_id, target=target)
    try:
        yield _format_sse("ping", {"connectedAt": now_utc().isoformat()})
        while True:
            try:
                message = subscriber.get(timeout=max(int(settings.exam_stream_ping_seconds or 15), 5))
            except queue.Empty:
                yield _format_sse("ping", {"connectedAt": now_utc().isoformat()})
                continue
            yield _format_sse(message.event, message.data)
    finally:
        _broker.unsubscribe(channel=channel, user_id=user_id, target=target, subscriber=subscriber)


def build_exam_stream_payload(db: Session, session_id: int) -> tuple[ExamSession | None, dict[str, Any] | None]:
    session = db.scalar(select(ExamSession).where(ExamSession.id == session_id))
    if not session:
        return None, None

    metrics = build_session_metric_map(db, [session]).get(session.id, {})
    resolved_final_score_ready = bool(metrics.get("finalScoreReady"))
    resolved_subjective_pending_count = int(metrics.get("subjectivePendingCount") or 0)
    resolved_subjective_processing_count = int(metrics.get("subjectiveProcessingCount") or 0)
    resolved_subjective_failed_count = int(metrics.get("subjectiveFailedCount") or 0)
    session_states = resolve_exam_session_states(
        status=session.status,
        final_score_ready=resolved_final_score_ready,
        subjective_pending_count=resolved_subjective_pending_count,
        subjective_processing_count=resolved_subjective_processing_count,
        subjective_failed_count=resolved_subjective_failed_count,
        has_reviewed=bool(session.reviewed_at),
    )
    payload = {
        "sessionId": int(session.id),
        "examCode": session.exam_code,
        "year": int(session.year or 0),
        "finalScoreReady": resolved_final_score_ready,
        "resultState": session_states["resultState"],
        "reviewState": session_states["reviewState"],
        "subjectivePendingCount": resolved_subjective_pending_count,
        "subjectiveProcessingCount": resolved_subjective_processing_count,
        "subjectiveGradedCount": int(metrics.get("subjectiveGradedCount") or 0),
        "subjectiveFailedCount": resolved_subjective_failed_count,
        "hasReviewed": bool(session.reviewed_at),
    }
    return session, payload


def publish_exam_session_event(db: Session, session_id: int, *, event: str = "session_updated") -> None:
    session, payload = build_exam_stream_payload(db, session_id)
    if not session or not payload:
        return

    _broker.publish(
        channel="session_result",
        user_id=int(session.user_id),
        target=build_exam_stream_target(channel="session_result", session_id=int(session.id)),
        event=event,
        data=payload,
    )
    _broker.publish(
        channel="landing_year",
        user_id=int(session.user_id),
        target=build_exam_stream_target(channel="landing_year", exam_code=session.exam_code, year=int(session.year)),
        event=event,
        data=payload,
    )

    if event == "session_updated" and payload["finalScoreReady"]:
        _broker.publish(
            channel="session_result",
            user_id=int(session.user_id),
            target=build_exam_stream_target(channel="session_result", session_id=int(session.id)),
            event="session_grading_completed",
            data=payload,
        )
        _broker.publish(
            channel="landing_year",
            user_id=int(session.user_id),
            target=build_exam_stream_target(channel="landing_year", exam_code=session.exam_code, year=int(session.year)),
            event="session_grading_completed",
            data=payload,
        )
