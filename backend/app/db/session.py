from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.base import Base

backend_root = Path(__file__).resolve().parents[2]


def resolve_database_url(raw_url: str) -> str:
    if not raw_url.startswith("sqlite:///./"):
        return raw_url

    relative_path = raw_url.removeprefix("sqlite:///./")
    absolute_path = (backend_root / relative_path).resolve().as_posix()
    return f"sqlite:///{absolute_path}"


database_url = resolve_database_url(settings.database_url)
is_sqlite = database_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}

engine = create_engine(database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.models import comment, question, user, user_question_tag, wrong_book_item  # noqa: F401

    Base.metadata.create_all(bind=engine)

    if not is_sqlite:
        return

    with engine.begin() as connection:
        columns = connection.execute(text("PRAGMA table_info(users)")).mappings().all()
        has_avatar = any(str(column.get("name")) == "avatar" for column in columns)
        if not has_avatar:
            connection.execute(text("ALTER TABLE users ADD COLUMN avatar VARCHAR(512) NOT NULL DEFAULT ''"))
