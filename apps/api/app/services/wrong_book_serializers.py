from datetime import UTC

from app.models import WrongBookItem


def serialize_wrong_book_item(item: WrongBookItem) -> dict:
    return {
        "questionUid": item.question_uid,
        "year": item.year,
        "questionId": item.question_id,
        "count": item.count,
        "lastTriggeredAt": int(item.last_triggered_at.replace(tzinfo=UTC).timestamp() * 1000),
    }


def serialize_wrong_book_result(*, question_uid: str, question_id: int, year: int) -> dict:
    return {
        "message": "ok",
        "questionUid": question_uid,
        "questionId": question_id,
        "year": year,
    }
