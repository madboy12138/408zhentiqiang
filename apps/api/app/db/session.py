from app.db.bootstrap import load_model_modules
from app.db.runtime import SessionLocal, connect_args, database_url, engine, get_db, is_sqlite, resolve_database_url
from app.db.schema import ensure_dev_schema_up_to_date
from app.db.seed import seed_dev_admin


def ensure_dev_data() -> None:
    ensure_dev_schema_up_to_date()
    load_model_modules()
    seed_dev_admin(engine=engine, session_factory=SessionLocal)


__all__ = [
    "SessionLocal",
    "connect_args",
    "database_url",
    "ensure_dev_data",
    "engine",
    "get_db",
    "is_sqlite",
    "resolve_database_url",
]
