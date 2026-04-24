from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.models import LearningActivity, Message, StudyPlan, Thread, UserKnowledgeState, UserProfile
from app.proactive.engine import ProactiveEngine
from app.scheduler import jobs
from app.services import deepseek


class FakeCooldown:
    def __init__(self, *, repeat: bool = False) -> None:
        self.repeat = repeat
        self.claimed: set[tuple[int, str]] = set()

    def claim(self, *, user_id: int, trigger_type: str, ttl_seconds: int) -> bool:
        key = (int(user_id), str(trigger_type))
        if not self.repeat and key in self.claimed:
            return False
        self.claimed.add(key)
        return True


class FakeGraph:
    def __init__(self) -> None:
        self.states: list[dict] = []

    def invoke(self, state: dict) -> dict:
        self.states.append(state)
        return {"route_kind": "push_chat_message"}


def _seed_completed_home(db, *, user_id: int = 42) -> Thread:
    profile = db.get(UserProfile, user_id)
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
    profile.onboarding_status = "completed"
    thread = db.scalar(select(Thread).where(Thread.user_id == user_id, Thread.kind == "home"))
    if thread is None:
        thread = Thread(user_id=user_id, kind="home")
        db.add(thread)
        db.flush()
    return thread


def _patch_no_immersion(monkeypatch) -> None:
    from app.orchestrator.nodes import immersion as immersion_node

    class NoLockState:
        def get_immersion_lock(self, user_id: int):
            return None

    monkeypatch.setattr(immersion_node, "get_session_state", lambda: NoLockState())


def _patch_persist_session(monkeypatch, SessionLocal) -> None:
    from app.orchestrator.nodes import persist as persist_node

    monkeypatch.setattr(persist_node, "SessionLocal", SessionLocal)


def _text_messages(SessionLocal) -> list[str]:
    with SessionLocal() as db:
        messages = db.scalars(select(Message).order_by(Message.created_at.asc())).all()
        return [
            str(part.get("text") or "")
            for message in messages
            for part in message.content or []
            if isinstance(part, dict) and part.get("type") == "text"
        ]


def test_proactive_scan_detects_long_silence(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    graph = FakeGraph()
    now = datetime(2026, 4, 25, 12, 0, tzinfo=UTC)
    with SessionLocal() as db:
        _seed_completed_home(db)
        db.add(
            LearningActivity(
                user_id=42,
                type="practice",
                ref_type="practice_session",
                ref_id="old-practice",
                duration_ms=20 * 60 * 1000,
                alignment="aligned",
                occurred_at=now - timedelta(hours=25),
            )
        )
        db.commit()

    result = ProactiveEngine(
        session_factory=SessionLocal,
        graph_factory=lambda: graph,
        cooldown_store=FakeCooldown(),
    ).scan(now=now)

    assert result.triggered_users == 1
    assert graph.states[0]["route"] == {"route_kind": "chat"}
    assert graph.states[0]["event"]["trigger_type"] == "long_silence"
    assert graph.states[0]["event_type"] == "proactive"


def test_proactive_scan_detects_weak_point_accumulation(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    graph = FakeGraph()
    with SessionLocal() as db:
        _seed_completed_home(db)
        for index in range(3):
            db.add(
                UserKnowledgeState(
                    user_id=42,
                    point_id=f"408-DS-WEAK-{index}",
                    mastery_score=0.3,
                    confidence=0.8,
                )
            )
        db.commit()

    result = ProactiveEngine(
        session_factory=SessionLocal,
        graph_factory=lambda: graph,
        cooldown_store=FakeCooldown(),
    ).scan(now=datetime(2026, 4, 25, 12, 0, tzinfo=UTC))

    assert result.triggered_users == 1
    assert graph.states[0]["event"]["trigger_type"] == "weak_point_accumulation"
    assert len(graph.states[0]["event"]["weak_points"]) == 3


def test_proactive_scan_detects_stage_end_date_plus_one(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    graph = FakeGraph()
    with SessionLocal() as db:
        _seed_completed_home(db)
        db.add(
            StudyPlan(
                user_id=42,
                valid_from=date(2026, 4, 1),
                valid_to=date(2026, 5, 20),
                is_active=True,
                generation_context_json={
                    "current_stage": {"name": "基础", "end_date": "2026-04-24"},
                    "stages": [
                        {"name": "基础", "end_date": "2026-04-24"},
                        {"name": "强化", "end_date": "2026-05-20"},
                    ],
                },
            )
        )
        db.commit()

    result = ProactiveEngine(
        session_factory=SessionLocal,
        graph_factory=lambda: graph,
        cooldown_store=FakeCooldown(),
    ).scan(now=datetime(2026, 4, 25, 8, 0, tzinfo=UTC))

    assert result.triggered_users == 1
    assert graph.states[0]["event"]["trigger_type"] == "plan_stage_boundary"
    assert graph.states[0]["event"]["stage_from"]["name"] == "基础"


def test_proactive_scan_skips_plan_without_stage_metadata(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    graph = FakeGraph()
    with SessionLocal() as db:
        _seed_completed_home(db)
        db.add(
            StudyPlan(
                user_id=42,
                valid_from=date(2026, 4, 1),
                valid_to=date(2026, 5, 20),
                is_active=True,
                generation_context_json={"rationale": "无阶段信息"},
            )
        )
        db.commit()

    result = ProactiveEngine(
        session_factory=SessionLocal,
        graph_factory=lambda: graph,
        cooldown_store=FakeCooldown(),
    ).scan(now=datetime(2026, 4, 25, 8, 0, tzinfo=UTC))

    assert result.triggered_users == 0
    assert result.skipped_users == 1
    assert graph.states == []


def test_proactive_cooldown_blocks_repeated_trigger(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    graph = FakeGraph()
    cooldown = FakeCooldown()
    now = datetime(2026, 4, 25, 12, 0, tzinfo=UTC)
    with SessionLocal() as db:
        _seed_completed_home(db)
        db.add(
            LearningActivity(
                user_id=42,
                type="practice",
                ref_type="practice_session",
                ref_id="old-practice",
                duration_ms=20 * 60 * 1000,
                alignment="aligned",
                occurred_at=now - timedelta(hours=25),
            )
        )
        db.commit()

    engine = ProactiveEngine(
        session_factory=SessionLocal,
        graph_factory=lambda: graph,
        cooldown_store=cooldown,
    )
    first = engine.scan(now=now)
    second = engine.scan(now=now)

    assert first.triggered_users == 1
    assert second.triggered_users == 0
    assert len(graph.states) == 1


def test_proactive_scan_job_wraps_engine_result(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    graph = FakeGraph()
    with SessionLocal() as db:
        _seed_completed_home(db)
        for index in range(3):
            db.add(
                UserKnowledgeState(
                    user_id=42,
                    point_id=f"408-OS-WEAK-{index}",
                    mastery_score=0.2,
                    confidence=0.7,
                )
            )
        db.commit()

    result = jobs.run_proactive_scan_job(
        now=datetime(2026, 4, 25, 9, 0, tzinfo=UTC),
        session_factory=SessionLocal,
        graph_factory=lambda: graph,
        cooldown_store=FakeCooldown(),
    )

    assert result.triggered_users == 1
    assert result.details["triggers"]["weak_point_accumulation"] == 1


def test_proactive_event_uses_conversation_agent_tool_call(
    sqlite_engine,
    monkeypatch,
) -> None:
    from app.orchestrator.nodes import conversation as conversation_module

    _, SessionLocal = sqlite_engine
    _patch_no_immersion(monkeypatch)
    _patch_persist_session(monkeypatch, SessionLocal)
    captured = {}
    with SessionLocal() as db:
        _seed_completed_home(db)
        for index in range(3):
            db.add(
                UserKnowledgeState(
                    user_id=42,
                    point_id=f"408-CN-WEAK-{index}",
                    mastery_score=0.25,
                    confidence=0.7,
                )
            )
        db.commit()

    async def fake_chat_completion_tool(**kwargs):
        captured.update(kwargs)
        return deepseek.ToolCall(
            name="push_chat_message",
            arguments={"chat_message": "我注意到有几处薄弱点堆在一起了，先用 15 分钟处理一个最小题组。"},
        )

    monkeypatch.setattr(conversation_module.deepseek, "chat_completion_tool", fake_chat_completion_tool)

    result = ProactiveEngine(
        session_factory=SessionLocal,
        cooldown_store=FakeCooldown(),
    ).scan(now=datetime(2026, 4, 25, 9, 0, tzinfo=UTC))

    assert result.triggered_users == 1
    assert "weak_point_accumulation" in captured["messages"][-1]["content"]
    assert _text_messages(SessionLocal) == [
        "我注意到有几处薄弱点堆在一起了，先用 15 分钟处理一个最小题组。"
    ]


def test_proactive_event_defers_during_immersion(sqlite_engine, monkeypatch) -> None:
    from app.state.redis_client import ImmersionLock

    _, SessionLocal = sqlite_engine

    class LockedState:
        def get_immersion_lock(self, user_id: int):
            return ImmersionLock(user_id=user_id, card_id="question-card-1", thread_id="practice")

    captured = []
    monkeypatch.setattr("app.orchestrator.nodes.immersion.get_session_state", lambda: LockedState())
    monkeypatch.setattr(
        "app.orchestrator.nodes.defer.enqueue_deferred_event",
        lambda user_id, event, reason=None: captured.append((user_id, event, reason)) or 1,
    )
    with SessionLocal() as db:
        _seed_completed_home(db)
        for index in range(3):
            db.add(
                UserKnowledgeState(
                    user_id=42,
                    point_id=f"408-CO-WEAK-{index}",
                    mastery_score=0.25,
                    confidence=0.7,
                )
            )
        db.commit()

    result = ProactiveEngine(
        session_factory=SessionLocal,
        cooldown_store=FakeCooldown(),
    ).scan(now=datetime(2026, 4, 25, 9, 0, tzinfo=UTC))

    assert result.triggered_users == 1
    assert captured[0][0] == 42
    assert captured[0][1]["event"]["trigger_type"] == "weak_point_accumulation"
    assert captured[0][2] == "immersion_lock:proactive"
