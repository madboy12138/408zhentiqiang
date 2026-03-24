"""题目序列化工具。

这里定义前后端共享的题目字段输出结构。学习端、管理端和模考链路都会复用，
因此字段命名需要保持稳定，尤其是 `questionUid` / `questionId` 这类身份字段。
"""

from app.models import Question


def serialize_question(item: Question) -> dict:
    # `id` 和 `dbId` 目前同时保留：前者兼容旧前端字段，后者明确表示数据库主键。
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
