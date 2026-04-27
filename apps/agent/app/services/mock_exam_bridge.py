from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    Uuid,
    and_,
    inspect,
    insert,
    select,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session


AGENT_SCHEMA = "kaoyan_agent"
MOCK_EXAM_ACTIVITY_TYPE = "mock_exam_session"
PLAN_POLICY_MODULE_NAME = "_kaoyan_agent_plan_policy"

metadata = MetaData()

study_plans = Table(
    "study_plans",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("user_id", Integer, nullable=False),
    Column("generated_at", DateTime(timezone=True)),
    Column("valid_from", Date, nullable=False),
    Column("valid_to", Date, nullable=False),
    Column("is_active", Boolean, nullable=False),
    schema=AGENT_SCHEMA,
)

plan_tasks = Table(
    "plan_tasks",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("plan_id", Uuid(as_uuid=True), nullable=False),
    Column("user_id", Integer, nullable=False),
    Column("date", Date, nullable=False),
    Column("section", String(16), nullable=False),
    Column("task_type", String(16), nullable=False),
    Column("status", String(16), nullable=False),
    Column("exam_code", String(16)),
    Column("mock_exam_year", Integer),
    Column("completed_at", DateTime(timezone=True)),
    Column("skipped_at", DateTime(timezone=True)),
    Column("sort_order", Integer, nullable=False),
    schema=AGENT_SCHEMA,
)

learning_activities = Table(
    "learning_activities",
    metadata,
    Column("id", Uuid(as_uuid=True), primary_key=True),
    Column("user_id", Integer, nullable=False),
    Column("type", String(32), nullable=False),
    Column("ref_type", String(32), nullable=False),
    Column("ref_id", Text, nullable=False),
    Column("duration_ms", Integer, nullable=False),
    Column("alignment", String(16), nullable=False),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    schema=AGENT_SCHEMA,
)


def now_utc() -> datetime:
    return datetime.now(UTC)


def _normalize_exam_code(value: str | None) -> str:
    return str(value or "").strip()


def _normalize_year(value: int | str | None) -> int:
    try:
        year = int(value or 0)
    except (TypeError, ValueError):
        return 0
    return year if year > 0 else 0


def _table_schema_for_bind(db: Session) -> str | None:
    bind = db.get_bind()
    return None if bind.dialect.name == "sqlite" else AGENT_SCHEMA


def _agent_tables_available(db: Session) -> bool:
    bind = db.get_bind()
    inspector = inspect(bind)
    schema = _table_schema_for_bind(db)
    if not all(
        inspector.has_table(table_name, schema=schema)
        for table_name in ("study_plans", "plan_tasks", "learning_activities")
    ):
        return False

    plan_task_columns = {column["name"] for column in inspector.get_columns("plan_tasks", schema=schema)}
    return {"exam_code", "mock_exam_year", "status"}.issubset(plan_task_columns)


def _load_plan_policy_module():
    existing = sys.modules.get(PLAN_POLICY_MODULE_NAME)
    if existing is not None:
        return existing

    module_path = Path(__file__).resolve().parent / "plan" / "policy.py"
    spec = importlib.util.spec_from_file_location(PLAN_POLICY_MODULE_NAME, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load plan policy hook from {module_path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[PLAN_POLICY_MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


def _load_active_plan_id(db: Session, *, user_id: int):
    return db.scalar(
        select(study_plans.c.id)
        .where(and_(study_plans.c.user_id == user_id, study_plans.c.is_active.is_(True)))
        .order_by(study_plans.c.generated_at.desc(), study_plans.c.id.desc())
        .limit(1)
    )


def _load_matching_task_id(db: Session, *, user_id: int, plan_id, exam_code: str, year: int):
    return db.scalar(
        select(plan_tasks.c.id)
        .where(
            and_(
                plan_tasks.c.user_id == user_id,
                plan_tasks.c.plan_id == plan_id,
                plan_tasks.c.task_type == "mock_exam",
                plan_tasks.c.exam_code == exam_code,
                plan_tasks.c.mock_exam_year == year,
                plan_tasks.c.status.in_(("pending", "in_progress", "rolled_over")),
                plan_tasks.c.completed_at.is_(None),
                plan_tasks.c.skipped_at.is_(None),
            )
        )
        .order_by(plan_tasks.c.date.asc(), plan_tasks.c.sort_order.asc(), plan_tasks.c.id.asc())
        .limit(1)
    )


def _activity_exists(db: Session, *, user_id: int, task_id) -> bool:
    activity_id = db.scalar(
        select(learning_activities.c.id)
        .where(
            and_(
                learning_activities.c.user_id == user_id,
                learning_activities.c.type == MOCK_EXAM_ACTIVITY_TYPE,
                learning_activities.c.ref_type == "plan_task",
                learning_activities.c.ref_id == str(task_id),
            )
        )
        .limit(1)
    )
    return activity_id is not None


def record_mock_exam_submission(
    db: Session,
    *,
    user_id: int,
    session_id: int | str,
    exam_code: str,
    year: int | str,
    occurred_at: datetime | None = None,
    duration_ms: int = 0,
) -> dict:
    normalized_exam_code = _normalize_exam_code(exam_code)
    normalized_year = _normalize_year(year)
    if user_id <= 0 or not normalized_exam_code or normalized_year <= 0 or not str(session_id or "").strip():
        return {"matched": False, "reason": "invalid_input"}

    if not _agent_tables_available(db):
        return {"matched": False, "reason": "agent_tables_missing"}

    try:
        plan_id = _load_active_plan_id(db, user_id=user_id)
        if plan_id is None:
            return {"matched": False, "reason": "active_plan_missing"}

        task_id = _load_matching_task_id(
            db,
            user_id=user_id,
            plan_id=plan_id,
            exam_code=normalized_exam_code,
            year=normalized_year,
        )
        if task_id is None:
            return {"matched": False, "reason": "plan_task_missing"}

        occurred = occurred_at or now_utc()
        activity_payload = {
            "user_id": user_id,
            "type": MOCK_EXAM_ACTIVITY_TYPE,
            "ref_type": "plan_task",
            "ref_id": str(task_id),
            "duration_ms": max(int(duration_ms or 0), 0),
            "alignment": "aligned",
            "occurred_at": occurred,
        }
        if not _activity_exists(db, user_id=user_id, task_id=task_id):
            db.execute(
                insert(learning_activities).values(
                    id=uuid4(),
                    **activity_payload,
                )
            )

        _load_plan_policy_module().evaluate_learning_activity(
            db,
            user_id=user_id,
            activity=activity_payload,
            include_plan_card_patch=False,
        )
    except SQLAlchemyError:
        raise

    return {"matched": True, "plan_task_id": str(task_id)}
