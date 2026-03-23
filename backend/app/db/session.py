from app.db.bootstrap import init_db as _init_db
from app.db.runtime import SessionLocal, connect_args, database_url, engine, get_db, is_sqlite, resolve_database_url


def init_db() -> None:
    _init_db(engine, is_sqlite=is_sqlite, session_factory=SessionLocal)


__all__ = [
    "SessionLocal",
    "connect_args",
    "database_url",
    "engine",
    "get_db",
    "init_db",
    "is_sqlite",
    "resolve_database_url",
]
