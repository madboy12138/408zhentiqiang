from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.services import inline_service
from app.services.inline import tool_runner


class _FakeDb:
    def __init__(self, dialect_name: str) -> None:
        self.executed: list[object] = []
        self._dialect_name = dialect_name

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def get_bind(self):
        return SimpleNamespace(dialect=SimpleNamespace(name=self._dialect_name))

    def execute(self, statement) -> None:
        self.executed.append(statement)

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None


def test_side_effect_tools_inject_statement_timeout(monkeypatch) -> None:
    for name in ("classify_ad_hoc_intent", "fetch_concept_explanation", "write_learning_activity"):
        fake_db = _FakeDb("postgresql")
        monkeypatch.setattr(tool_runner, "SessionLocal", lambda db=fake_db: db)
        monkeypatch.setattr(tool_runner, "execute_tool", lambda *_args, **_kwargs: {"ok": True})

        result = tool_runner._run_tool_executor(
            name=name,
            caller_user_id=42,
            arguments={},
        )

        assert result == {"ok": True}
        assert len(fake_db.executed) == 1
        assert str(fake_db.executed[0]) == "SELECT set_config('statement_timeout', :ms, true)"
        assert fake_db.executed[0].compile().params["ms"] == str(settings.tool_db_statement_timeout_ms)


def test_read_only_tool_does_not_inject_statement_timeout(monkeypatch) -> None:
    fake_db = _FakeDb("postgresql")
    monkeypatch.setattr(tool_runner, "SessionLocal", lambda: fake_db)
    monkeypatch.setattr(tool_runner, "execute_tool", lambda *_args, **_kwargs: {"ok": True})

    result = tool_runner._run_tool_executor(
        name="get_today_plan",
        caller_user_id=42,
        arguments={},
    )

    assert result == {"ok": True}
    assert fake_db.executed == []


def _pg_activity_count(db) -> int:
    return int(db.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()")) or 0)


def test_pg_timeout_does_not_leak_connection(monkeypatch) -> None:
    pytest.importorskip("psycopg")
    try:
        with inline_service.SessionLocal() as db:
            if db.get_bind().dialect.name != "postgresql":
                pytest.skip("PostgreSQL-only leak assertion")
            before_count = _pg_activity_count(db)
    except SQLAlchemyError as exc:
        pytest.skip(f"PostgreSQL is unavailable: {exc}")

    def slow_execute_tool(db, *_args, **_kwargs):
        db.execute(text("SELECT pg_sleep(3)"))
        return {"ok": True}

    monkeypatch.setattr(tool_runner, "execute_tool", slow_execute_tool)

    async def run_with_timeout():
        return await asyncio.wait_for(
            asyncio.to_thread(
                tool_runner._run_tool_executor,
                name="fetch_concept_explanation",
                caller_user_id=42,
                arguments={"point_id": "ds.linear.array"},
            ),
            timeout=1,
        )

    with pytest.raises(asyncio.TimeoutError):
        asyncio.run(run_with_timeout())

    time.sleep(3.5)
    with inline_service.SessionLocal() as db:
        after_count = _pg_activity_count(db)
    assert after_count <= before_count + 1
