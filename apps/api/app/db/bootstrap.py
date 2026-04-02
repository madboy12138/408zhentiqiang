from app.db.base import Base


def load_model_modules() -> None:
    from app.models import comment, exam_session, knowledge_guide, question, user, user_answer_submission, user_question_tag, wrong_book_item  # noqa: F401


def create_all_tables(engine) -> None:
    """Test-only helper for ephemeral SQLite databases."""
    load_model_modules()
    Base.metadata.create_all(bind=engine)
