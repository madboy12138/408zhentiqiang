from __future__ import annotations

import tempfile
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from app.api.v1 import cards, health, me, onboarding, scheduler, snippet, threads
from app.core.config import settings
from app.db.base import Base
from app.db.bootstrap import load_model_modules
from app.db.session import get_db


DIAGNOSTIC_SEED_ROWS = [
    ("q_db0fa589c7064116b7e5b751f97c8778", "DS", "A", ["408-DS-2-1"]),
    ("q_36e8a53e470e45dd9d2d438fb8554271", "DS", "C", ["408-DS-4-2"]),
    ("q_fabd5e15eae44e69bf9603bca8adbb2b", "CO", "C", ["408-CO-1-1"]),
    ("q_7dcfd0c42a2241139b327bd5b3336c2c", "CO", "B", ["408-CO-2-2"]),
    ("q_8b959a723e1a414397495730845a9bd0", "OS", "C", ["408-OS-1-1"]),
    ("q_9d6a89f8ba5842b19a078367dbfd6dea", "OS", "A", ["408-OS-2-4"]),
    ("q_c7b4f0dcb6a04123965eacfbc13e3234", "CN", "B", ["408-CN-1-1"]),
    ("q_133427bd4ee641f1a9e912bb457d39e5", "CN", "B", ["408-CN-3-2"]),
]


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
        for index, (question_uid, section, answer, point_ids) in enumerate(DIAGNOSTIC_SEED_ROWS, start=1):
            db.execute(
                text(
                    """
                    INSERT INTO questions (
                        id, question_uid, exam_code, year, question_id, answer_type, question_type,
                        scorer_key, rubric_template_key, rubric_template_version, result_view_key,
                        section, score, title, stem, analysis, point_ids, options, answer,
                        sub_questions, grading_rubric, grading_rubric_draft, created_at, updated_at
                    )
                    VALUES (
                        :id, :question_uid, '408', 2026, :question_id, 'single_choice', 'choice',
                        '', '', '', '', :section, 2, :title, :stem, '', :point_ids, :options, :answer,
                        '[]', '{}', '{}', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                    )
                    """
                ),
                {
                    "id": index,
                    "question_uid": question_uid,
                    "question_id": index,
                    "section": section.lower(),
                    "title": f"{section} 诊断题 {index}",
                    "stem": f"{section} 诊断题干 {index}",
                    "point_ids": json.dumps(point_ids),
                    "options": json.dumps(
                        [
                            {"key": "A", "text": "选项 A"},
                            {"key": "B", "text": "选项 B"},
                            {"key": "C", "text": "选项 C"},
                            {"key": "D", "text": "选项 D"},
                        ],
                        ensure_ascii=False,
                    ),
                    "answer": answer,
                },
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
    app.include_router(onboarding.router, prefix="/api/v1")
    app.include_router(snippet.router, prefix="/api/v1")
    app.include_router(scheduler.router, prefix="/api/v1")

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
