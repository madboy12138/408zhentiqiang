from app.db.base import Base


def load_model_modules() -> None:
    from app.models import (  # noqa: F401
        comment,
        exam_question_type_binding,
        exam_session,
        question,
        question_type_definition,
        rubric_template,
        user,
        user_answer_submission,
        user_question_tag,
        wrong_book_item,
    )


def create_all_tables(engine) -> None:
    """Test-only helper for ephemeral SQLite databases."""
    load_model_modules()
    Base.metadata.create_all(bind=engine)
