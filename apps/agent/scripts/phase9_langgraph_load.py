from __future__ import annotations

import argparse
import json
import math
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.bootstrap import load_model_modules
from app.models import Thread, User
from app.orchestrator.graph import build_agent_graph


AGENT_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = AGENT_ROOT.parents[1]


@dataclass(frozen=True)
class ScenarioResult:
    name: str
    users: int
    ok_count: int
    error_count: int
    p50_ms: int | None
    p95_ms: int | None
    max_ms: int | None
    threshold_ms: int
    threshold_met: bool
    errors: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "users": self.users,
            "ok_count": self.ok_count,
            "error_count": self.error_count,
            "p50_ms": self.p50_ms,
            "p95_ms": self.p95_ms,
            "max_ms": self.max_ms,
            "threshold_ms": self.threshold_ms,
            "threshold_met": self.threshold_met,
            "errors": self.errors,
        }


class NoImmersionState:
    def get_immersion_lock(self, _user_id: int):
        return None


def _resolve_output(path_text: str | None) -> Path | None:
    if not path_text:
        return None
    path = Path(path_text)
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path


def _build_session_factory(db_path: Path):
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    ).execution_options(schema_translate_map={"kaoyan_agent": None, "public": None})

    @event.listens_for(engine, "connect")
    def _sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    load_model_modules()
    Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _patch_runtime(SessionLocal) -> None:
    from app.orchestrator.nodes import immersion as immersion_node
    from app.orchestrator.nodes import persist as persist_node

    persist_node.SessionLocal = SessionLocal
    immersion_node.get_session_state = lambda: NoImmersionState()


def _seed_users(SessionLocal, *, users: int) -> dict[int, str]:
    thread_ids: dict[int, str] = {}
    with SessionLocal() as db:
        for user_id in range(1, users + 1):
            db.add(User(id=user_id, account=f"phase9_user_{user_id}", email=None))
            thread = Thread(user_id=user_id, kind="home")
            db.add(thread)
            db.flush()
            thread_ids[user_id] = str(thread.id)
        db.commit()
    return thread_ids


def _percentile(values: list[int], percentile: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil((percentile / 100) * len(ordered)) - 1))
    return ordered[index]


def _time_call(fn: Callable[[], Any]) -> tuple[int, str | None]:
    started = time.perf_counter()
    try:
        fn()
        return int((time.perf_counter() - started) * 1000), None
    except Exception as exc:
        return int((time.perf_counter() - started) * 1000), f"{type(exc).__name__}: {exc}"


def _run_scenario(
    *,
    name: str,
    users: int,
    thread_ids: dict[int, str],
    state_factory: Callable[[int, str], dict[str, Any]],
    threshold_ms: int,
) -> ScenarioResult:
    durations: list[int] = []
    errors: list[str] = []

    def invoke(user_id: int) -> tuple[int, str | None]:
        thread_id = thread_ids[user_id]
        return _time_call(lambda: build_agent_graph().invoke(state_factory(user_id, thread_id)))

    with ThreadPoolExecutor(max_workers=users) as executor:
        futures = [executor.submit(invoke, user_id) for user_id in range(1, users + 1)]
        for future in as_completed(futures):
            duration, error = future.result()
            if error is None:
                durations.append(duration)
            else:
                errors.append(error)

    p95 = _percentile(durations, 95)
    return ScenarioResult(
        name=name,
        users=users,
        ok_count=len(durations),
        error_count=len(errors),
        p50_ms=_percentile(durations, 50),
        p95_ms=p95,
        max_ms=max(durations) if durations else None,
        threshold_ms=threshold_ms,
        threshold_met=bool(p95 is not None and p95 < threshold_ms and not errors),
        errors=errors[:10],
    )


def _chat_state(user_id: int, thread_id: str) -> dict[str, Any]:
    return {
        "user_id": user_id,
        "thread_id": thread_id,
        "source": "phase9_load",
        "event_type": "load_test",
        "event": {"event_type": "load_test", "scenario": "chat_message"},
        "route": {"route_kind": "push_chat_message"},
        "chat_message": f"phase9 load probe for user {user_id}",
    }


def _card_state(user_id: int, thread_id: str) -> dict[str, Any]:
    return {
        "user_id": user_id,
        "thread_id": thread_id,
        "source": "phase9_load",
        "event_type": "load_test",
        "event": {"event_type": "load_test", "scenario": "wrong_book_card"},
        "route": {"route_kind": "generate_card"},
        "target_card_type": "wrong_book_card",
        "generator_input": {
            "kind": "card",
            "due_today_count": 3,
            "total_open_count": 9,
            "recent_added_count": 1,
        },
    }


def run_load(*, users: int) -> dict[str, Any]:
    temp_db = tempfile.NamedTemporaryFile(prefix="phase9-langgraph-load-", suffix=".db", delete=False)
    db_path = Path(temp_db.name)
    temp_db.close()
    engine = None
    try:
        engine, SessionLocal = _build_session_factory(db_path)
        _patch_runtime(SessionLocal)
        thread_ids = _seed_users(SessionLocal, users=users)
        scenarios = [
            _run_scenario(
                name="conversation_push_chat_message",
                users=users,
                thread_ids=thread_ids,
                state_factory=_chat_state,
                threshold_ms=2000,
            ),
            _run_scenario(
                name="generator_wrong_book_card",
                users=users,
                thread_ids=thread_ids,
                state_factory=_card_state,
                threshold_ms=5000,
            ),
        ]
        return {
            "generated_at": datetime.now(UTC).isoformat(),
            "users": users,
            "mode": "deterministic_local_langgraph",
            "llm_calls": False,
            "database": "temp_sqlite",
            "scenarios": [scenario.to_dict() for scenario in scenarios],
            "passed": all(scenario.threshold_met for scenario in scenarios),
        }
    finally:
        if engine is not None:
            engine.dispose()
        db_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Phase 9 deterministic LangGraph load probe.")
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--output", help="Optional JSON report path, relative to repo root.")
    args = parser.parse_args()

    users = max(1, min(int(args.users or 50), 200))
    report = run_load(users=users)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    output = _resolve_output(args.output)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
