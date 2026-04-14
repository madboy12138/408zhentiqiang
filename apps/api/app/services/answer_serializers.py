from datetime import UTC

from app.models import UserAnswerSubmission, UserQuestionTag


def serialize_submission(item: UserAnswerSubmission, attempt_count: int) -> dict:
    submitted_at = item.submitted_at
    if submitted_at.tzinfo is None:
        submitted_at = submitted_at.replace(tzinfo=UTC)

    return {
        "id": item.id,
        "examCode": item.exam_code,
        "questionUid": item.question_uid,
        "year": item.year,
        "questionId": item.question_id,
        "questionType": item.question_type,
        "questionTypeCode": item.question_type,
        "selectedOption": item.selected_option,
        "subjectiveAnswer": item.subjective_answer,
        "isCorrect": item.is_correct,
        "attemptCount": attempt_count,
        "submittedAt": int(submitted_at.timestamp() * 1000),
    }


def serialize_tag_item(item: UserQuestionTag) -> dict:
    return {
        "examCode": item.exam_code,
        "questionUid": item.question_uid,
        "year": item.year,
        "questionId": item.question_id,
        "tag": item.tag,
    }


def serialize_tag_result(*, exam_code: str, question_uid: str, year: int, question_id: int, tag: str) -> dict:
    return {
        "message": "ok",
        "examCode": exam_code,
        "questionUid": question_uid,
        "year": year,
        "questionId": question_id,
        "tag": tag,
    }
