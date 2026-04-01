from app.db.base import Base
from app.db.seed import seed_dev_admin


def load_model_modules() -> None:
    from app.models import comment, exam_session, knowledge_guide, question, user, user_answer_submission, user_question_tag, wrong_book_item  # noqa: F401


def init_db(engine, *, is_sqlite: bool, session_factory) -> None:
    load_model_modules()
    Base.metadata.create_all(bind=engine)
    seed_dev_admin(session_factory)
