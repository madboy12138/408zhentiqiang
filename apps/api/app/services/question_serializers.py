"""题目序列化工具。

这里定义前后端共享的题目字段输出结构。学习端、管理端和模考链路都会复用，
因此字段命名需要保持稳定，尤其是 `questionUid` / `questionId` 这类身份字段。
"""

from app.models import Question


def serialize_question(item: Question) -> dict:
    return {
        "id": item.id,
        "questionUid": item.question_uid,
        "examCode": item.exam_code,
        "year": item.year,
        "questionId": item.question_id,
        "answerType": item.answer_type,
        "questionType": item.question_type,
        "questionTypeCode": item.question_type,
        "scorerKey": item.scorer_key,
        "rubricTemplateKey": item.rubric_template_key,
        "rubricVersion": item.rubric_template_version,
        "resultViewKey": item.result_view_key,
        "section": item.section,
        "score": item.score,
        "title": item.title,
        "stem": item.stem,
        "analysis": item.analysis,
        "pointIds": item.point_ids,
        "options": item.options,
        "answer": item.answer,
        "subQuestions": item.sub_questions,
        "gradingRubric": item.grading_rubric or {},
    }
