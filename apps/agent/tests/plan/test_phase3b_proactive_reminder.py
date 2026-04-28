from __future__ import annotations

from datetime import date, timedelta
from uuid import UUID

from app.models import StudyPlan, Thread
from app.services.plan.candidates import adopt_plan_candidate, upsert_review_task_candidate
from app.services.thread_service import build_thread_stream


class FakeCooldownStore:
    def __init__(self) -> None:
        self.claimed: set[tuple[int, str]] = set()
        self.claims: list[tuple[int, str, int]] = []

    def claim(self, *, user_id: int, trigger_type: str, ttl_seconds: int) -> bool:
        self.claims.append((int(user_id), str(trigger_type), int(ttl_seconds)))
        key = (int(user_id), str(trigger_type))
        if key in self.claimed:
            return False
        self.claimed.add(key)
        return True


def _text_deltas(events) -> list[str]:
    return [
        str(event.payload.get("text_delta") or event.payload.get("text") or "")
        for event in events
        if event.event_name == "content.delta" and event.payload.get("type") == "text"
    ]


def test_home_reconnect_emits_plan_adjustment_proactive_once_until_candidates_change(
    sqlite_engine,
    monkeypatch,
) -> None:
    _, SessionLocal = sqlite_engine
    target_date = date.today() + timedelta(days=1)
    cooldown = FakeCooldownStore()
    monkeypatch.setattr("app.proactive.plan_adjustment_check.RedisCooldownStore", lambda: cooldown)

    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home")
        db.add(thread)
        db.add(
            StudyPlan(
                user_id=42,
                valid_from=date.today(),
                valid_to=date.today() + timedelta(days=7),
                is_active=True,
            )
        )
        candidate = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "phase3b-proactive",
                "target_date": target_date.isoformat(),
                "question_uids": ["q-phase3b-proactive"],
                "wrong_question_uids": ["q-phase3b-proactive"],
                "point_ids": ["ds.linear.array"],
                "point_name": "数组与顺序表",
                "title": "复习：数组与顺序表",
                "explanation": "来自本次低分练习。",
            },
        )
        db.commit()
        thread_id = str(thread.id)
        candidate_id = str(candidate.id)

    with SessionLocal() as db:
        first_events = build_thread_stream(
            db,
            thread_id=UUID(thread_id),
            user_id=42,
            last_event_id=0,
        )
    first_last_seq = max(event.seq for event in first_events)

    first_texts = _text_deltas(first_events)
    assert first_texts[-1] == "你有 1 条建议待确认，主要是关于 数组与顺序表 的复习。来自本次低分练习。要不要现在看看？"
    assert cooldown.claims[0][2] == 24 * 60 * 60

    with SessionLocal() as db:
        second_events = build_thread_stream(
            db,
            thread_id=UUID(thread_id),
            user_id=42,
            last_event_id=first_last_seq,
        )
        second_last_seq = max([first_last_seq, *[event.seq for event in second_events]])

    assert _text_deltas(second_events) == []
    assert len(cooldown.claims) == 2
    assert cooldown.claims[0][1] == cooldown.claims[1][1]

    with SessionLocal() as db:
        adopt_plan_candidate(db, user_id=42, candidate_id=candidate_id)
        db.commit()

    with SessionLocal() as db:
        third_events = build_thread_stream(
            db,
            thread_id=UUID(thread_id),
            user_id=42,
            last_event_id=second_last_seq,
        )

    assert _text_deltas(third_events) == []
    assert len(cooldown.claims) == 2
