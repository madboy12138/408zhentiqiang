from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.question_identity import generate_question_uid
from app.core.security import hash_password
from app.db.base import Base
from app.models import Comment, Question, User, UserAnswerSubmission, UserQuestionTag, WrongBookItem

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


def sqlite_has_column(connection, table_name: str, column_name: str) -> bool:
    columns = connection.execute(text(f"PRAGMA table_info({table_name})")).mappings().all()
    return any(str(column.get("name")) == column_name for column in columns)


def sqlite_ensure_column(connection, table_name: str, column_name: str, ddl: str) -> None:
    if sqlite_has_column(connection, table_name, column_name):
        return
    connection.execute(text(ddl))


def backfill_question_identity() -> None:
    with SessionLocal() as db:
        questions = db.scalars(select(Question).order_by(Question.id.asc())).all()
        question_uid_by_legacy: dict[tuple[int, int], str] = {}
        question_uid_by_db_id: dict[str, str] = {}
        changed = False

        for question in questions:
            if not str(question.question_uid or "").strip():
                question.question_uid = generate_question_uid()
                db.add(question)
                changed = True
            question_uid = str(question.question_uid or "").strip()
            question_uid_by_legacy[(question.year, question.question_id)] = question_uid
            question_uid_by_db_id[str(question.id)] = question_uid

        for item in db.scalars(select(UserQuestionTag)).all():
            question_uid = question_uid_by_legacy.get((item.year, item.question_id), "")
            if question_uid and item.question_uid != question_uid:
                item.question_uid = question_uid
                db.add(item)
                changed = True

        for item in db.scalars(select(WrongBookItem)).all():
            question_uid = question_uid_by_legacy.get((item.year, item.question_id), "")
            if question_uid and item.question_uid != question_uid:
                item.question_uid = question_uid
                db.add(item)
                changed = True

        for item in db.scalars(select(UserAnswerSubmission)).all():
            question_uid = question_uid_by_legacy.get((item.year, item.question_id), "")
            if question_uid and item.question_uid != question_uid:
                item.question_uid = question_uid
                db.add(item)
                changed = True

        for item in db.scalars(select(Comment)).all():
            legacy_key = str(item.question_id or "").strip()
            question_uid = (
                str(item.question_uid or "").strip()
                or question_uid_by_db_id.get(legacy_key, "")
            )
            if question_uid and item.question_uid != question_uid:
                item.question_uid = question_uid
                db.add(item)
                changed = True

        if changed:
            db.commit()


def init_db() -> None:
    from app.models import comment, question, user, user_answer_submission, user_question_tag, wrong_book_item  # noqa: F401

    Base.metadata.create_all(bind=engine)

    if is_sqlite:
        with engine.begin() as connection:
            sqlite_ensure_column(
                connection,
                "users",
                "avatar",
                "ALTER TABLE users ADD COLUMN avatar VARCHAR(512) NOT NULL DEFAULT ''",
            )
            sqlite_ensure_column(
                connection,
                "users",
                "role",
                "ALTER TABLE users ADD COLUMN role VARCHAR(32) NOT NULL DEFAULT 'user'",
            )
            sqlite_ensure_column(
                connection,
                "questions",
                "question_uid",
                "ALTER TABLE questions ADD COLUMN question_uid VARCHAR(64) NOT NULL DEFAULT ''",
            )
            sqlite_ensure_column(
                connection,
                "user_question_tags",
                "question_uid",
                "ALTER TABLE user_question_tags ADD COLUMN question_uid VARCHAR(64) NOT NULL DEFAULT ''",
            )
            sqlite_ensure_column(
                connection,
                "wrong_book_items",
                "question_uid",
                "ALTER TABLE wrong_book_items ADD COLUMN question_uid VARCHAR(64) NOT NULL DEFAULT ''",
            )
            sqlite_ensure_column(
                connection,
                "user_answer_submissions",
                "question_uid",
                "ALTER TABLE user_answer_submissions ADD COLUMN question_uid VARCHAR(64) NOT NULL DEFAULT ''",
            )
            sqlite_ensure_column(
                connection,
                "comments",
                "question_uid",
                "ALTER TABLE comments ADD COLUMN question_uid VARCHAR(64) NOT NULL DEFAULT ''",
            )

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

        backfill_question_identity()

        with engine.begin() as connection:
            connection.execute(
                text("CREATE UNIQUE INDEX IF NOT EXISTS ix_questions_question_uid ON questions(question_uid)")
            )
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_user_question_tags_question_uid ON user_question_tags(question_uid)")
            )
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_wrong_book_items_question_uid ON wrong_book_items(question_uid)")
            )
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_user_answer_submissions_question_uid ON user_answer_submissions(question_uid)")
            )
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_comments_question_uid ON comments(question_uid)")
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
