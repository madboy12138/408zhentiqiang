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
    assert "kaoyan_agent.user_profile" in table_names
    assert "kaoyan_agent.session_state" in table_names
    assert "kaoyan_agent.idempotency_keys" in table_names
    assert "kaoyan_agent.self_assessments" in table_names
    assert "kaoyan_agent.learning_activities" in table_names
    assert "kaoyan_agent.ad_hoc_intents" in table_names
    assert "kaoyan_agent.concept_explanations" in table_names
    assert "kaoyan_agent.diagnostic_tests" in table_names
    assert "kaoyan_agent.diagnostic_answers" in table_names
    assert "kaoyan_agent.daily_retrospectives" in table_names
    assert "kaoyan_agent.plan_adjustment_candidates" in table_names
    assert "kaoyan_agent.study_plans" in table_names
    assert "kaoyan_agent.plan_tasks" in table_names
    assert "kaoyan_agent.practice_sessions" in table_names
    assert "kaoyan_agent.question_attempts" in table_names
    assert "kaoyan_agent.review_sessions" in table_names
    assert "kaoyan_agent.review_attempts" in table_names
    assert "kaoyan_agent.user_knowledge_states" in table_names
    assert "kaoyan_agent.user_activity_streaks" in table_names
    assert "kaoyan_agent.plan_generations" in table_names
    assert "public.wrong_book_items" in table_names

    message_columns = set(Base.metadata.tables["kaoyan_agent.messages"].columns.keys())
    assert {"origin", "coach_persona", "previous_version_id"} <= message_columns

    thread_event_columns = set(Base.metadata.tables["kaoyan_agent.thread_events"].columns.keys())
    assert {"payload_schema_version", "deferred_at", "deferred_reason"} <= thread_event_columns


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
    assert "user_profile" in names
    assert "session_state" in names
    assert "idempotency_keys" in names
    assert "self_assessments" in names
    assert "learning_activities" in names
    assert "ad_hoc_intents" in names
    assert "concept_explanations" in names
    assert "diagnostic_tests" in names
    assert "diagnostic_answers" in names
    assert "daily_retrospectives" in names
    assert "plan_adjustment_candidates" in names
    assert "study_plans" in names
    assert "plan_tasks" in names
    assert "practice_sessions" in names
    assert "question_attempts" in names
    assert "review_sessions" in names
    assert "review_attempts" in names
    assert "user_knowledge_states" in names
    assert "user_activity_streaks" in names
    assert "plan_generations" in names
    assert "wrong_book_items" in names


def test_agent_alembic_head_is_plan_adjustment_candidate_groups() -> None:
    versions_dir = Path(__file__).resolve().parents[1] / "alembic" / "versions"
    revisions = sorted(path.stem for path in versions_dir.glob("*.py"))
    assert revisions[-1] == "0017_plan_generation_mode"
