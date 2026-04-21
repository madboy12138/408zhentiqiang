from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, text

from app.db.base import Base
from app.db.bootstrap import load_model_modules


def test_agent_metadata_includes_expected_tables() -> None:
    load_model_modules()
    table_names = set(Base.metadata.tables)
    assert "kaoyan_agent.threads" in table_names
    assert "kaoyan_agent.messages" in table_names
    assert "kaoyan_agent.thread_events" in table_names


def test_sqlite_schema_translate_can_create_tables(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'agent.db').as_posix()}", connect_args={"check_same_thread": False})
    engine = engine.execution_options(schema_translate_map={"kaoyan_agent": None, "public": None})
    Base.metadata.create_all(bind=engine)

    with engine.connect() as connection:
        result = connection.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        names = {row[0] for row in result}

    assert "threads" in names
    assert "messages" in names
    assert "thread_events" in names
