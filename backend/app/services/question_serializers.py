from app.models import Question


def serialize_question(item: Question) -> dict:
    return {
        "id": item.id,
        "dbId": item.id,
        "questionUid": item.question_uid,
        "year": item.year,
        "questionId": item.question_id,
        "type": item.type,
        "subject": item.subject,
        "title": item.title,
        "stem": item.stem,
        "analysis": item.analysis,
        "pointIds": item.point_ids,
        "options": item.options,
        "answer": item.answer,
        "subQuestions": item.sub_questions,
    }
