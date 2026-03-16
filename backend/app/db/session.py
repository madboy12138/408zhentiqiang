from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.models import User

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


if is_sqlite:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.models import comment, question, user, user_answer_submission, user_question_tag, wrong_book_item  # noqa: F401

    Base.metadata.create_all(bind=engine)

    if is_sqlite:
        with engine.begin() as connection:
            columns = connection.execute(text("PRAGMA table_info(users)")).mappings().all()
            has_avatar = any(str(column.get("name")) == "avatar" for column in columns)
            has_role = any(str(column.get("name")) == "role" for column in columns)
            if not has_avatar:
                connection.execute(text("ALTER TABLE users ADD COLUMN avatar VARCHAR(512) NOT NULL DEFAULT ''"))
            if not has_role:
                connection.execute(text("ALTER TABLE users ADD COLUMN role VARCHAR(32) NOT NULL DEFAULT 'user'"))

            # Historical local runs may have left orphaned rows before foreign keys were enabled.
            connection.execute(
                text("DELETE FROM user_answer_submissions WHERE user_id NOT IN (SELECT id FROM users)")
            )
            connection.execute(
                text("DELETE FROM user_question_tags WHERE user_id NOT IN (SELECT id FROM users)")
            )
            connection.execute(
                text("DELETE FROM wrong_book_items WHERE user_id NOT IN (SELECT id FROM users)")
            )
            connection.execute(
                text("DELETE FROM comments WHERE user_id NOT IN (SELECT id FROM users)")
            )
            connection.execute(
                text("DELETE FROM comments WHERE parent_id IS NOT NULL AND parent_id NOT IN (SELECT id FROM comments)")
            )
            connection.execute(
                text("DELETE FROM comment_likes WHERE user_id NOT IN (SELECT id FROM users)")
            )
            connection.execute(
                text("DELETE FROM comment_likes WHERE comment_id NOT IN (SELECT id FROM comments)")
            )

    seed_dev_admin()


def seed_dev_admin() -> None:
    if settings.env != "dev" or not settings.admin_seed_enabled:
        return

    account = str(settings.admin_seed_account or "").strip()
    password = str(settings.admin_seed_password or "")
    if not account or len(password) < 6:
        return

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.account == account))
        if user:
            if user.role != "admin":
                user.role = "admin"
                db.add(user)
                db.commit()
            return

        db.add(
            User(
                account=account,
                name=str(settings.admin_seed_name or account).strip() or account,
                password_hash=hash_password(password),
                role="admin",
            )
        )
        db.commit()
