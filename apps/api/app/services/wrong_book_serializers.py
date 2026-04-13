from datetime import UTC

from app.models import WrongBookItem


def serialize_wrong_book_item(item: WrongBookItem) -> dict:
    return {
        "examCode": item.exam_code,
        "questionUid": item.question_uid,
        "year": item.year,
        "questionId": item.question_id,
        "count": item.count,
        "lastTriggeredAt": int(item.last_triggered_at.replace(tzinfo=UTC).timestamp() * 1000),
    }


def serialize_wrong_book_result(*, exam_code: str, question_uid: str, question_id: int, year: int) -> dict:
    return {
        "message": "ok",
        "examCode": exam_code,
        "questionUid": question_uid,
        "questionId": question_id,
        "year": year,
    }
