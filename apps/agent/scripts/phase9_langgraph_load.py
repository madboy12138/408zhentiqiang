from __future__ import annotations

import argparse
import json
import math
import os
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from sqlalchemy import create_engine, delete, event, func, inspect, select, text
from sqlalchemy.orm import sessionmaker

from app.core.config import (
    AGENT_CONVERSATION_TASK,
    llm_task_model,
    reload_llm_settings,
    settings,
)
from zhentiqiang_llm import task_env_prefix
from app.db.base import Base
from app.db.bootstrap import load_model_modules
from app.db.session import build_sync_database_url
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


def _is_sqlite_url(database_url: str) -> bool:
    return database_url.startswith("sqlite")


def _build_session_factory(database_url: str, *, init_schema: bool):
    sync_database_url = build_sync_database_url(database_url)
    engine_kwargs: dict[str, Any] = {"future": True, "pool_pre_ping": True}
    if _is_sqlite_url(sync_database_url):
        engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
    elif sync_database_url.startswith("postgresql"):
        engine_kwargs.update({"pool_size": 20, "max_overflow": 20})
        engine_kwargs["connect_args"] = {
            "options": f"-c statement_timeout={max(int(settings.tool_db_statement_timeout_ms), 1)}"
        }

    engine = create_engine(sync_database_url, **engine_kwargs)
    if _is_sqlite_url(sync_database_url):
        engine = engine.execution_options(schema_translate_map={"kaoyan_agent": None, "public": None})

        @event.listens_for(engine, "connect")
        def _sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    if init_schema:
        load_model_modules()
        Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _build_temp_session_factory(db_path: Path):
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


def _insert_seed_user(db, *, user_id: int, account: str) -> None:
    bind = db.get_bind()
    dialect_name = bind.dialect.name
    schema = "public" if dialect_name == "postgresql" else None
    columns = {column["name"] for column in inspect(bind).get_columns("users", schema=schema)}
    values: dict[str, Any] = {
        "id": user_id,
        "account": account,
    }
    if "email" in columns:
        values["email"] = None
    if "password_hash" in columns:
        values["password_hash"] = "phase9-load-not-for-login"
    if "name" in columns:
        values["name"] = "Phase9 Load User"
    if "avatar" in columns:
        values["avatar"] = ""
    if "role" in columns:
        values["role"] = "user"
    if "auth_mode" in columns:
        values["auth_mode"] = "password"
    if "local_uuid" in columns:
        values["local_uuid"] = str(uuid4())

    column_clause = ", ".join(values)
    param_clause = ", ".join(f":{key}" for key in values)
    table_name = "public.users" if schema else "users"
    db.execute(text(f"INSERT INTO {table_name} ({column_clause}) VALUES ({param_clause})"), values)


def _seed_users(SessionLocal, *, users: int, run_id: str) -> tuple[dict[int, str], list[int]]:
    thread_ids: dict[int, str] = {}
    user_ids: list[int] = []
    with SessionLocal() as db:
        max_user_id = int(db.scalar(select(func.max(User.id))) or 0)
        for index in range(1, users + 1):
            user_id = max_user_id + index
            user_ids.append(user_id)
            _insert_seed_user(db, user_id=user_id, account=f"phase9_load_{run_id}_{index}")
            db.flush()
            thread = Thread(user_id=user_id, kind="home")
            db.add(thread)
            db.flush()
            thread_ids[user_id] = str(thread.id)
        db.commit()
    return thread_ids, user_ids


def _cleanup_seeded_users(SessionLocal, *, user_ids: list[int]) -> None:
    if not user_ids:
        return
    with SessionLocal() as db:
        db.execute(delete(User).where(User.id.in_(user_ids)))
        db.commit()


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
    result_validator: Callable[[dict[str, Any]], None] | None = None,
) -> ScenarioResult:
    durations: list[int] = []
    errors: list[str] = []

    def invoke(user_id: int) -> tuple[int, str | None]:
        thread_id = thread_ids[user_id]

        def call() -> None:
            result = build_agent_graph().invoke(state_factory(user_id, thread_id))
            if result_validator is not None:
                result_validator(result)

        return _time_call(call)

    with ThreadPoolExecutor(max_workers=users) as executor:
        futures = [executor.submit(invoke, user_id) for user_id in sorted(thread_ids)]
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
        threshold_met=bool(p95 is not None and p95 <= threshold_ms and not errors),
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


def _llm_chat_state(round_index: int) -> Callable[[int, str], dict[str, Any]]:
    def state(user_id: int, thread_id: str) -> dict[str, Any]:
        return {
            "user_id": user_id,
            "thread_id": thread_id,
            "source": "phase9_live_load",
            "event_type": "load_test",
            "event": {
                "event_type": "load_test",
                "scenario": "conversation_llm_chat",
                "round": round_index,
            },
            "route": {"route_kind": "chat"},
            "input_text": (
                "我今天状态一般，请用一句话告诉我现在最该做的一个小任务。"
                f"这是第 {round_index} 轮压测消息，用户 {user_id}。"
            ),
            "conversation_history": [],
            "coach_persona": "balanced",
            "user_context": {
                "study_phase": "first_pass",
                "recent_response_pattern": "normal",
                "today_minutes": 60,
                "weak_sections": ["DS"],
            },
        }

    return state


def _assert_live_llm_result(result: dict[str, Any]) -> None:
    route = result.get("route")
    route_data = route if isinstance(route, dict) else {}
    reason = str(route_data.get("reason") or "")
    if route_data.get("fallback") is True or reason.startswith("llm_error:"):
        raise RuntimeError(f"live LLM call fell back: {reason or 'unknown'}")


def _conversation_threshold_ms(model: str) -> int:
    if model in {"deepseek-v4-pro", "deepseek-reasoner"}:
        return 12000
    return 6000


def _database_label(*, database_url: str | None, explicit_label: str | None, llm_calls: bool) -> str:
    if explicit_label:
        return explicit_label
    if not database_url:
        return "temp_sqlite"
    sync_url = build_sync_database_url(database_url)
    if sync_url.startswith("postgresql"):
        return "prod_postgres_mirror" if llm_calls else "configured_postgres"
    if sync_url.startswith("sqlite"):
        return "configured_sqlite"
    return "configured_database"


def run_load(
    *,
    users: int,
    llm_calls: bool = False,
    database_url: str | None = None,
    database_label: str | None = None,
    conversation_rounds: int = 1,
    conversation_model: str | None = None,
    init_schema: bool = False,
    cleanup_seeded_data: bool = True,
) -> dict[str, Any]:
    temp_db = None
    db_path: Path | None = None
    if not database_url:
        temp_db = tempfile.NamedTemporaryFile(prefix="phase9-langgraph-load-", suffix=".db", delete=False)
        db_path = Path(temp_db.name)
        temp_db.close()
    engine = None
    SessionLocal = None
    seeded_user_ids: list[int] = []
    run_id = uuid4().hex[:8]
    try:
        if database_url:
            engine, SessionLocal = _build_session_factory(database_url, init_schema=init_schema)
        else:
            assert db_path is not None
            engine, SessionLocal = _build_temp_session_factory(db_path)
        _patch_runtime(SessionLocal)
        thread_ids, seeded_user_ids = _seed_users(SessionLocal, users=users, run_id=run_id)
        active_conversation_model = conversation_model or llm_task_model(AGENT_CONVERSATION_TASK)
        scenarios = []
        if llm_calls:
            rounds = max(1, min(int(conversation_rounds or 1), 5))
            for round_index in range(1, rounds + 1):
                scenarios.append(
                    _run_scenario(
                        name=f"conversation_llm_chat_round_{round_index}",
                        users=users,
                        thread_ids=thread_ids,
                        state_factory=_llm_chat_state(round_index),
                        threshold_ms=_conversation_threshold_ms(active_conversation_model),
                        result_validator=_assert_live_llm_result,
                    )
                )
        else:
            scenarios.append(
                _run_scenario(
                    name="conversation_push_chat_message",
                    users=users,
                    thread_ids=thread_ids,
                    state_factory=_chat_state,
                    threshold_ms=2000,
                )
            )
        scenarios.append(
            _run_scenario(
                name="generator_wrong_book_card",
                users=users,
                thread_ids=thread_ids,
                state_factory=_card_state,
                threshold_ms=12000 if llm_calls else 5000,
            )
        )
        return {
            "generated_at": datetime.now(UTC).isoformat(),
            "users": users,
            "mode": "live_llm_langgraph" if llm_calls else "deterministic_local_langgraph",
            "llm_calls": bool(llm_calls),
            "database": _database_label(
                database_url=database_url,
                explicit_label=database_label,
                llm_calls=llm_calls,
            ),
            "conversation_rounds": max(1, min(int(conversation_rounds or 1), 5)) if llm_calls else 0,
            "conversation_model": active_conversation_model if llm_calls else "",
            "seeded_user_count": len(seeded_user_ids),
            "seeded_data_cleanup": bool(database_url and cleanup_seeded_data),
            "scenarios": [scenario.to_dict() for scenario in scenarios],
            "passed": all(scenario.threshold_met for scenario in scenarios),
        }
    finally:
        if database_url and cleanup_seeded_data and SessionLocal is not None:
            _cleanup_seeded_users(SessionLocal, user_ids=seeded_user_ids)
        if engine is not None:
            engine.dispose()
        if db_path is not None:
            db_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Phase 9 LangGraph load probe.")
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--llm-calls", action="store_true", help="Call the real ConversationAgent LLM path.")
    parser.add_argument("--conversation-rounds", type=int, default=1, help="LLM conversation rounds per user.")
    parser.add_argument("--conversation-model", help="Optional DeepSeek model override for live conversation calls.")
    parser.add_argument("--database-url", help="Database URL for seeded load data. Defaults to settings.database_url when --llm-calls is set.")
    parser.add_argument("--database-label", help="Safe report label for the database target.")
    parser.add_argument("--init-schema", action="store_true", help="Create SQLAlchemy tables before seeding. Use only for disposable databases.")
    parser.add_argument("--keep-seeded-data", action="store_true", help="Keep seeded load-test users and threads after the run.")
    parser.add_argument("--output", help="Optional JSON report path, relative to repo root.")
    args = parser.parse_args()

    users = max(1, min(int(args.users or 50), 200))
    if args.conversation_model:
        os.environ[f"{task_env_prefix(AGENT_CONVERSATION_TASK)}_MODEL"] = str(args.conversation_model)
        reload_llm_settings(env_file=None, dotenv_overrides_env=False)
    database_url = args.database_url or (settings.database_url if args.llm_calls else None)
    report = run_load(
        users=users,
        llm_calls=bool(args.llm_calls),
        database_url=database_url,
        database_label=args.database_label,
        conversation_rounds=int(args.conversation_rounds or 1),
        conversation_model=args.conversation_model,
        init_schema=bool(args.init_schema),
        cleanup_seeded_data=not bool(args.keep_seeded_data),
    )
    text = json.dumps(report, ensure_ascii=False, indent=2)
    output = _resolve_output(args.output)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
