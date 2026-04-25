from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Boolean, Column, Date, DateTime, Integer, MetaData, String, Table, Text, Uuid, and_, inspect, select, update
from sqlalchemy.orm import Session


AGENT_SCHEMA = "kaoyan_agent"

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

ACTIVITY_TASK_TYPES = {
    "practice_session": "practice",
    "review_session": "review",
    "mock_exam_session": "mock_exam",
    "diagnostic": "diagnostic",
}

COMPLETABLE_STATUSES = ("pending", "in_progress", "rolled_over")


def _schema_for_bind(db: Session) -> str | None:
    bind = db.get_bind()
    return None if bind.dialect.name == "sqlite" else AGENT_SCHEMA


def _tables_available(db: Session) -> bool:
    bind = db.get_bind()
    inspector = inspect(bind)
    schema = _schema_for_bind(db)
    if not all(
        inspector.has_table(table_name, schema=schema)
        for table_name in ("study_plans", "plan_tasks", "learning_activities")
    ):
        return False
    task_columns = {column["name"] for column in inspector.get_columns("plan_tasks", schema=schema)}
    return {"status", "completed_at", "skipped_at"}.issubset(task_columns)


def _value(activity, key: str):
    if isinstance(activity, dict):
        return activity.get(key)
    return getattr(activity, key, None)


def _coerce_uuid(value) -> UUID | None:
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        return None


def _occurred_at(activity) -> datetime:
    value = _value(activity, "occurred_at")
    if isinstance(value, datetime):
        return value
    return datetime.now(UTC)


def _load_active_plan_id(db: Session, *, user_id: int):
    return db.scalar(
        select(study_plans.c.id)
        .where(and_(study_plans.c.user_id == user_id, study_plans.c.is_active.is_(True)))
        .order_by(study_plans.c.generated_at.desc(), study_plans.c.id.desc())
        .limit(1)
    )


def _task_id_from_ref(db: Session, *, user_id: int, activity, expected_task_type: str | None):
    ref_type = str(_value(activity, "ref_type") or "").strip()
    if ref_type != "plan_task":
        return None
    task_id = _coerce_uuid(_value(activity, "ref_id"))
    if task_id is None:
        return None
    filters = [
        plan_tasks.c.id == task_id,
        plan_tasks.c.user_id == user_id,
        plan_tasks.c.status.in_(COMPLETABLE_STATUSES),
        plan_tasks.c.completed_at.is_(None),
        plan_tasks.c.skipped_at.is_(None),
    ]
    if expected_task_type:
        filters.append(plan_tasks.c.task_type == expected_task_type)
    return db.scalar(select(plan_tasks.c.id).where(and_(*filters)).limit(1))


def _first_matching_active_task(db: Session, *, user_id: int, task_type: str):
    plan_id = _load_active_plan_id(db, user_id=user_id)
    if plan_id is None:
        return None
    return db.scalar(
        select(plan_tasks.c.id)
        .where(
            and_(
                plan_tasks.c.user_id == user_id,
                plan_tasks.c.plan_id == plan_id,
                plan_tasks.c.task_type == task_type,
                plan_tasks.c.status.in_(COMPLETABLE_STATUSES),
                plan_tasks.c.completed_at.is_(None),
                plan_tasks.c.skipped_at.is_(None),
            )
        )
        .order_by(plan_tasks.c.date.asc(), plan_tasks.c.sort_order.asc(), plan_tasks.c.id.asc())
        .limit(1)
    )


def check_and_complete(db: Session, *, user_id: int, activity) -> dict:
    activity_type = str(_value(activity, "type") or "").strip()
    expected_task_type = ACTIVITY_TASK_TYPES.get(activity_type)
    if user_id <= 0 or expected_task_type is None:
        return {"completed": False, "reason": "unsupported_activity"}
    if not _tables_available(db):
        return {"completed": False, "reason": "agent_tables_missing"}

    task_id = _task_id_from_ref(db, user_id=user_id, activity=activity, expected_task_type=expected_task_type)
    if task_id is None:
        task_id = _first_matching_active_task(db, user_id=user_id, task_type=expected_task_type)
    if task_id is None:
        return {"completed": False, "reason": "plan_task_missing"}

    occurred = _occurred_at(activity)
    result = db.execute(
        update(plan_tasks)
        .where(
            and_(
                plan_tasks.c.id == task_id,
                plan_tasks.c.user_id == user_id,
                plan_tasks.c.status.in_(COMPLETABLE_STATUSES),
                plan_tasks.c.completed_at.is_(None),
                plan_tasks.c.skipped_at.is_(None),
            )
        )
        .values(status="done", completed_at=occurred)
    )
    completed = bool(result.rowcount)
    if completed:
        db.expire_all()
    return {"completed": completed, "plan_task_id": str(task_id)}
