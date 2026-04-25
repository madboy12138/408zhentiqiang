from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def build_sync_database_url(database_url: str) -> str:
    if database_url.startswith("postgresql+asyncpg://"):
        return database_url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)
    return database_url


database_url = build_sync_database_url(settings.database_url)
is_sqlite = database_url.startswith("sqlite")


def _build_engine():
    kwargs: dict[str, object] = {"future": True, "pool_pre_ping": True}
    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
    elif database_url.startswith("postgresql"):
        timeout_ms = max(int(settings.tool_db_statement_timeout_ms), 1)
        kwargs["connect_args"] = {"options": f"-c statement_timeout={timeout_ms}"}
    return create_engine(database_url, **kwargs)


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_dev_data() -> None:
    from app.db.schema import ensure_dev_schema_up_to_date

    ensure_dev_schema_up_to_date()
