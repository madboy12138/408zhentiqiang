from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from app.api.v1 import cards, health, me, threads
from app.core.config import settings
from app.db.base import Base
from app.db.bootstrap import load_model_modules
from app.db.session import get_db


@pytest.fixture()
def sqlite_engine():
    temp_db = tempfile.NamedTemporaryFile(prefix="agent-tests-", suffix=".db", delete=False)
    temp_db.close()
    engine = create_engine(f"sqlite:///{Path(temp_db.name).as_posix()}", connect_args={"check_same_thread": False})
    engine = engine.execution_options(schema_translate_map={"kaoyan_agent": None, "public": None})

    @event.listens_for(engine, "connect")
    def _sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    load_model_modules()
    Base.metadata.create_all(bind=engine)

    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with SessionLocal() as db:
        db.execute(
            text("INSERT INTO users (id, account, email, created_at) VALUES (:id, :account, :email, CURRENT_TIMESTAMP)"),
            {"id": 42, "account": "agent_user", "email": "agent@example.com"},
        )
        db.execute(
            text("INSERT INTO users (id, account, email, created_at) VALUES (:id, :account, :email, CURRENT_TIMESTAMP)"),
            {"id": 7, "account": "other_user", "email": None},
        )
        db.commit()

    try:
        yield engine, SessionLocal
    finally:
        engine.dispose()
        Path(temp_db.name).unlink(missing_ok=True)


@pytest.fixture()
def app_client(sqlite_engine, monkeypatch):
    engine, SessionLocal = sqlite_engine
    monkeypatch.setattr(settings, "sse_heartbeat_seconds", 0)
    app = FastAPI()
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(me.router, prefix="/api/v1")
    app.include_router(threads.router, prefix="/api/v1")
    app.include_router(cards.router, prefix="/api/v1")

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
