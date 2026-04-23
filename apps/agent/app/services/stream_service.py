from __future__ import annotations

import time
from uuid import UUID

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import ThreadEvent
from app.services.thread_service import (
    StreamEvent,
    format_sse_event,
    hydrate_thread_event_payload,
    load_message_roles_for_events,
)


def iter_thread_stream(
    *,
    thread_id: UUID,
    initial_events: list[StreamEvent],
    heartbeat_seconds: int,
    poll_interval_seconds: float,
):
    last_seq = 0
    for event in initial_events:
        yield format_sse_event(seq=event.seq, event_name=event.event_name, payload=event.payload)
        last_seq = max(last_seq, int(event.seq))

    if heartbeat_seconds <= 0:
        return

    poll_interval = max(float(poll_interval_seconds), 0.1)
    while True:
        time.sleep(poll_interval)
        with SessionLocal() as db:
            rows = db.scalars(
                select(ThreadEvent)
                .where(ThreadEvent.thread_id == thread_id)
                .where(ThreadEvent.seq > last_seq)
                .order_by(ThreadEvent.seq.asc())
            ).all()
            role_by_message_id = load_message_roles_for_events(db, rows)
        for row in rows:
            last_seq = int(row.seq)
            yield format_sse_event(
                seq=row.seq,
                event_name=row.event_name,
                payload=hydrate_thread_event_payload(row, role_by_message_id),
            )
        if not rows:
            yield ": ping\n\n"
