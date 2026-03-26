from sqlalchemy import select

from app.core.question_identity import generate_question_uid
from app.db.base import Base
from app.db.seed import seed_dev_admin
from app.db.sqlite_compat import finalize_sqlite_schema, prepare_sqlite_schema
from app.models import Comment, KnowledgeGuide, Question, UserAnswerSubmission, UserQuestionTag, WrongBookItem


def backfill_question_identity(session_factory) -> None:
    with session_factory() as db:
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
            question_uid = str(item.question_uid or "").strip() or question_uid_by_db_id.get(legacy_key, "")
            if question_uid and item.question_uid != question_uid:
                item.question_uid = question_uid
                db.add(item)
                changed = True

        if changed:
            db.commit()
def load_model_modules() -> None:
    from app.models import comment, exam_session, knowledge_guide, question, user, user_answer_submission, user_question_tag, wrong_book_item  # noqa: F401


def init_db(engine, *, is_sqlite: bool, session_factory) -> None:
    load_model_modules()
    Base.metadata.create_all(bind=engine)

    if is_sqlite:
        with engine.begin() as connection:
            prepare_sqlite_schema(connection)

        backfill_question_identity(session_factory)

        with engine.begin() as connection:
            finalize_sqlite_schema(connection)

    seed_dev_admin(session_factory)
