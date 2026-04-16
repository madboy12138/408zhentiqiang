"""学习端作答与题目标记服务。

这里统一处理标签写入、提交记录回放以及单题作答入库，保证学习端围绕
`question_uid` 建立稳定身份，而不是继续依赖易变的年份/题号组合。
"""

from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.exam_fields import answer_type_uses_formula_submission, answer_type_uses_option_selection
from app.models import User, UserAnswerSubmission, UserQuestionTag
from app.services.answer_serializers import serialize_submission, serialize_tag_item, serialize_tag_result
from app.services.blank_scoring import build_blank_scoring_result
from app.services.question_lookup import find_question_by_identity
from app.services.service_errors import NotFoundError, ValidationError


ALLOWED_TAGS = {"unanswered", "correct", "wrong", "answered"}


def list_question_tags(db: Session, *, user: User, exam_code: str) -> dict:
    items = db.scalars(
        select(UserQuestionTag)
        .where(UserQuestionTag.user_id == user.id, UserQuestionTag.exam_code == exam_code)
        .order_by(UserQuestionTag.updated_at.desc())
    ).all()
    return {"items": [serialize_tag_item(item) for item in items]}


def upsert_question_tag(
    db: Session,
    *,
    user: User,
    exam_code: str,
    question_uid: str,
    tag: str,
) -> dict:
    normalized_tag = str(tag or "").strip()
    if normalized_tag not in ALLOWED_TAGS:
        raise ValidationError("标签不合法")

    question = find_question_by_identity(db, question_uid=question_uid, exam_code=exam_code)
    if not question:
        raise NotFoundError("题目不存在")

    # `unanswered` 在标签语义上等同于清空用户标记，而不是保存一条显式记录。
    if normalized_tag == "unanswered":
        db.execute(
            delete(UserQuestionTag).where(
                UserQuestionTag.user_id == user.id,
                UserQuestionTag.question_uid == question.question_uid,
            )
        )
        db.commit()
        return serialize_tag_result(
            exam_code=question.exam_code,
            question_uid=question.question_uid,
            year=question.year,
            question_id=question.question_id,
            tag=normalized_tag,
        )

    existing = db.scalar(
        select(UserQuestionTag).where(
            UserQuestionTag.user_id == user.id,
            UserQuestionTag.question_uid == question.question_uid,
        )
    )

    if existing:
        existing.question_uid = question.question_uid
        existing.year = question.year
        existing.question_id = question.question_id
        existing.tag = normalized_tag
        db.add(existing)
    else:
        db.add(
            UserQuestionTag(
                user_id=user.id,
                exam_code=question.exam_code,
                question_uid=question.question_uid,
                year=question.year,
                question_id=question.question_id,
                tag=normalized_tag,
            )
        )

    db.commit()
    return serialize_tag_result(
        exam_code=question.exam_code,
        question_uid=question.question_uid,
        year=question.year,
        question_id=question.question_id,
        tag=normalized_tag,
    )


def list_answer_submissions(db: Session, *, user: User, exam_code: str, year: int | None = None) -> dict:
    stmt = select(UserAnswerSubmission).where(
        UserAnswerSubmission.user_id == user.id,
        UserAnswerSubmission.exam_code == exam_code,
    )
    if year is not None:
        stmt = stmt.where(UserAnswerSubmission.year == year)

    submissions = db.scalars(
        stmt.order_by(UserAnswerSubmission.submitted_at.desc(), UserAnswerSubmission.id.desc())
    ).all()

    latest_by_key: dict[str, UserAnswerSubmission] = {}
    attempt_counts: dict[str, int] = {}
    for item in submissions:
        # 同一题可能提交多次：列表里保留最新一条，但尝试次数仍要完整累计，
        # 供前端展示“第几次作答”等元信息。
        key = str(item.question_uid or "").strip()
        if not key:
            continue
        attempt_counts[key] = attempt_counts.get(key, 0) + 1
        if key not in latest_by_key:
            latest_by_key[key] = item

    items = [
        serialize_submission(
            item,
            attempt_counts[str(item.question_uid or "").strip()],
        )
        for item in latest_by_key.values()
    ]
    items.sort(key=lambda entry: int(entry["submittedAt"]), reverse=True)
    return {"items": items}


def submit_answer(
    db: Session,
    *,
    user: User,
    exam_code: str,
    question_uid: str,
    selected_option: str | None,
    subjective_answer: str | None,
) -> dict:
    """校验题型约束后写入一条新的作答记录。"""
    question = find_question_by_identity(db, question_uid=question_uid, exam_code=exam_code)
    if not question:
        raise NotFoundError("题目不存在")

    normalized_selected_option = str(selected_option or "").strip()
    normalized_subjective_answer = str(subjective_answer or "").strip()
    is_correct: bool | None = None

    if answer_type_uses_option_selection(question.answer_type):
        # 选择题必须提交合法选项，且文本答案字段会被强制清空，
        # 防止前端混传历史草稿时污染客观题记录。
        option_keys = {
            str(item.get("key") or "").strip()
            for item in question.options
            if isinstance(item, dict)
        }
        if not normalized_selected_option:
            raise ValidationError("请选择答案")
        if normalized_selected_option not in option_keys:
            raise ValidationError("选项不合法")
        normalized_subjective_answer = ""
        is_correct = normalized_selected_option == str(question.answer or "").strip()
    elif answer_type_uses_formula_submission(question.answer_type):
        normalized_selected_option = ""
        if not normalized_subjective_answer:
            raise ValidationError("请填写答案")
        if len(normalized_subjective_answer) > 1000:
            raise ValidationError("填空题作答内容过长")
        scoring_result = build_blank_scoring_result(
            question=question,
            grading_rubric=question.grading_rubric or {},
            answer_text=normalized_subjective_answer,
            item_score=int(question.score or 0),
        )
        is_correct = scoring_result.get("extension", {}).get("matchStatus") == "matched"
    else:
        # 主观题不做自动判分，只保留文本答案并限制长度。
        normalized_selected_option = ""
        if len(normalized_subjective_answer) > 5000:
            raise ValidationError("主观题作答内容过长")

    submission = UserAnswerSubmission(
        user_id=user.id,
        exam_code=question.exam_code,
        question_uid=question.question_uid,
        year=question.year,
        question_id=question.question_id,
        question_type=question.question_type,
        selected_option=normalized_selected_option,
        subjective_answer=normalized_subjective_answer,
        is_correct=is_correct,
        submitted_at=datetime.now(UTC),
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)

    # 次数统计单独查询，保证返回给前端的是这道题的累计作答次数，
    # 而不是仅凭当前请求在内存里估算。
    attempt_count = db.scalar(
        select(func.count())
        .select_from(UserAnswerSubmission)
        .where(
            UserAnswerSubmission.user_id == user.id,
            UserAnswerSubmission.question_uid == question.question_uid,
        )
    ) or 0

    return serialize_submission(submission, int(attempt_count))
