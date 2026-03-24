"""整卷模考会话的生命周期服务。

这个模块集中维护模考会话状态机：按年份创建考试快照、自动清理已超时会话、
在会话进行中保存答案，以及在交卷或超时后完成客观题判分。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExamSession, ExamSessionAnswer, ExamSessionItem, Question, User
from app.services.exam_serializers import as_utc, now_utc, serialize_exam_answer, serialize_exam_item, serialize_exam_session
from app.services.service_errors import ConflictError, NotFoundError, ValidationError


ALLOWED_EXAM_MODES = {"year_full"}


@dataclass
class ExamSessionBundle:
    items: list[ExamSessionItem]
    answers: list[ExamSessionAnswer]
    questions: list[Question]
    answer_map: dict[str, ExamSessionAnswer]
    question_map: dict[str, Question]


def load_session_bundle(db: Session, session: ExamSession) -> ExamSessionBundle:
    """一次性加载关联数据，保证判分和序列化使用同一份会话快照。"""
    items = db.scalars(
        select(ExamSessionItem).where(ExamSessionItem.session_id == session.id).order_by(ExamSessionItem.order_no.asc())
    ).all()
    answers = db.scalars(
        select(ExamSessionAnswer).where(ExamSessionAnswer.session_id == session.id).order_by(ExamSessionAnswer.id.asc())
    ).all()
    questions = db.scalars(select(Question).where(Question.question_uid.in_([item.question_uid for item in items]))).all()
    return ExamSessionBundle(
        items=items,
        answers=answers,
        questions=questions,
        answer_map={answer.question_uid: answer for answer in answers},
        question_map={question.question_uid: question for question in questions},
    )


def resolve_session_or_404(db: Session, session_id: int, user: User) -> ExamSession:
    session = db.scalar(select(ExamSession).where(ExamSession.id == session_id, ExamSession.user_id == user.id))
    if not session:
        raise NotFoundError("考试不存在")
    expire_session_if_needed(db, session)
    return session


def resolve_session_item_or_404(db: Session, session: ExamSession, question_uid: str) -> tuple[ExamSessionItem, Question]:
    item = db.scalar(
        select(ExamSessionItem).where(
            ExamSessionItem.session_id == session.id,
            ExamSessionItem.question_uid == question_uid,
        )
    )
    if not item:
        raise NotFoundError("考试题目不存在")

    question = db.scalar(select(Question).where(Question.question_uid == question_uid))
    if not question:
        raise NotFoundError("题目不存在")

    return item, question


def normalize_choice_option_keys(question: Question) -> set[str]:
    keys: set[str] = set()
    for option in question.options or []:
        key = str((option or {}).get("key") if isinstance(option, dict) else "").strip().upper()
        if key:
            keys.add(key)
    return keys


def score_question_item(question: Question) -> int:
    return 2 if question.type == "choice" else 0


def finalize_session(db: Session, session: ExamSession, status: str = "submitted") -> ExamSession:
    """结束会话，并完成所有可自动判分的客观题计分。"""
    bundle = load_session_bundle(db, session)
    objective_score = 0
    objective_total_score = 0

    for item in bundle.items:
        question = bundle.question_map.get(item.question_uid)
        if not question or question.type != "choice":
            continue

        objective_total_score += item.score
        answer = bundle.answer_map.get(item.question_uid)
        if not answer:
            continue

        is_correct = str(answer.selected_option or "").strip().upper() == str(question.answer or "").strip().upper()
        answer.is_correct = is_correct
        answer.score_awarded = item.score if is_correct else 0
        answer.saved_at = now_utc()
        db.add(answer)
        if is_correct:
            objective_score += item.score

    session.status = status
    session.submitted_at = now_utc()
    session.objective_score = objective_score
    session.objective_total_score = objective_total_score
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def expire_session_if_needed(db: Session, session: ExamSession) -> None:
    if session.status != "in_progress":
        return
    expires_at = as_utc(session.expires_at)
    if expires_at and expires_at > now_utc():
        return
    finalize_session(db, session, status="expired")


def expire_user_in_progress_sessions(db: Session, user_id: int) -> list[ExamSession]:
    # 读取场景也要顺带做过期检查，这样用户重连后立刻看到的就是
    # 后端最终会执行的终态，而不是一个已经失效的进行中状态。
    sessions = db.scalars(
        select(ExamSession)
        .where(ExamSession.user_id == user_id, ExamSession.status == "in_progress")
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    ).all()
    for session in sessions:
        expire_session_if_needed(db, session)
    return sessions


def build_exam_detail_payload(db: Session, session: ExamSession) -> dict:
    bundle = load_session_bundle(db, session)
    return {
        "session": serialize_exam_session(session),
        "items": [serialize_exam_item(item, bundle.question_map.get(item.question_uid)) for item in bundle.items],
        "answers": [serialize_exam_answer(answer) for answer in bundle.answers],
        "serverNow": now_utc(),
    }


def create_exam_session(
    db: Session,
    *,
    user: User,
    mode: str,
    year: int,
    duration_minutes: int,
) -> dict:
    """按年份快照生成一场新的进行中模考会话。"""
    normalized_mode = str(mode or "").strip() or "year_full"
    if normalized_mode not in ALLOWED_EXAM_MODES:
        raise ValidationError("暂不支持的考试模式")

    # 先清理已超时会话，再检查是否还有进行中的考试。
    # 这样用户超时后可以直接恢复到正确状态，不需要手工清旧数据。
    expire_user_in_progress_sessions(db, user.id)
    existing = db.scalar(
        select(ExamSession)
        .where(ExamSession.user_id == user.id, ExamSession.status == "in_progress")
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    )
    if existing and existing.status == "in_progress":
        raise ConflictError({"message": "已有未完成考试", "sessionId": existing.id})

    questions = db.scalars(
        select(Question).where(Question.year == year).order_by(Question.question_id.asc(), Question.id.asc())
    ).all()
    if not questions:
        raise NotFoundError("该年份暂无可用题目")

    started_at = now_utc()
    session = ExamSession(
        user_id=user.id,
        mode=normalized_mode,
        year=year,
        status="in_progress",
        duration_minutes=duration_minutes,
        started_at=started_at,
        expires_at=started_at + timedelta(minutes=duration_minutes),
    )
    db.add(session)
    db.flush()

    items: list[ExamSessionItem] = []
    for index, question in enumerate(questions, start=1):
        items.append(
            ExamSessionItem(
                session_id=session.id,
                question_uid=question.question_uid,
                year=question.year,
                question_id=question.question_id,
                order_no=index,
                subject=question.subject,
                question_type=question.type,
                score=score_question_item(question),
            )
        )

    db.add_all(items)
    db.commit()
    db.refresh(session)

    return {
        "session": serialize_exam_session(session),
        "items": [serialize_exam_item(item, question) for item, question in zip(items, questions, strict=False)],
    }


def get_current_exam_session_payload(db: Session, *, user: User) -> dict:
    expire_user_in_progress_sessions(db, user.id)
    session = db.scalar(
        select(ExamSession)
        .where(ExamSession.user_id == user.id, ExamSession.status == "in_progress")
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    )
    return {"session": serialize_exam_session(session) if session else None}


def get_exam_session_detail_payload(db: Session, *, user: User, session_id: int) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    return build_exam_detail_payload(db, session)


def save_exam_answer(
    db: Session,
    *,
    user: User,
    session_id: int,
    question_uid: str,
    selected_option: str,
    subjective_answer: str,
    is_marked: bool,
) -> dict:
    """按题型约束归一化后，保存单题作答记录。"""
    session = resolve_session_or_404(db, session_id, user)
    if session.status != "in_progress":
        raise ConflictError("考试已结束，不能继续作答")

    _item, question = resolve_session_item_or_404(db, session, question_uid)
    normalized_option = str(selected_option or "").strip().upper()
    normalized_subjective_answer = str(subjective_answer or "").strip()

    if question.type == "choice":
        # 选择题只保留所选选项 key，顺手清空文本答案，
        # 避免旧的主观题草稿误混进客观题数据里。
        if normalized_option:
            option_keys = normalize_choice_option_keys(question)
            if normalized_option not in option_keys:
                raise ValidationError("选项无效")
        normalized_subjective_answer = ""
    else:
        normalized_option = ""
        if len(normalized_subjective_answer) > 5000:
            raise ValidationError("主观题答案不能超过 5000 个字符")

    answer = db.scalar(
        select(ExamSessionAnswer).where(
            ExamSessionAnswer.session_id == session.id,
            ExamSessionAnswer.question_uid == question_uid,
        )
    )
    if not answer:
        answer = ExamSessionAnswer(session_id=session.id, question_uid=question_uid)

    answer.selected_option = normalized_option
    answer.subjective_answer = normalized_subjective_answer
    answer.is_marked = bool(is_marked)
    answer.saved_at = now_utc()
    answer.is_correct = None
    answer.score_awarded = 0
    db.add(answer)
    db.commit()
    db.refresh(answer)

    return {"message": "ok", "savedAt": answer.saved_at, "answer": serialize_exam_answer(answer)}


def submit_exam_session_payload(db: Session, *, user: User, session_id: int) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status == "submitted":
        return {"message": "submitted", "sessionId": session.id, "status": session.status}
    if session.status == "expired":
        return {"message": "expired", "sessionId": session.id, "status": session.status}

    session = finalize_session(db, session, status="submitted")
    return {"message": "submitted", "sessionId": session.id, "status": session.status}


def list_exam_history_payload(db: Session, *, user: User) -> dict:
    from app.services.exam_stats import build_session_metric_map

    expire_user_in_progress_sessions(db, user.id)
    sessions = db.scalars(
        select(ExamSession).where(ExamSession.user_id == user.id).order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    ).all()
    # 历史列表直接复用统计映射，这样前端展示耗时和主观题作答覆盖度时
    # 不需要再发一轮补充请求。
    metric_map = build_session_metric_map(db, sessions)
    return {
        "items": [
            serialize_exam_session(
                session,
                used_minutes=None if session.status == "in_progress" else metric_map.get(session.id, {}).get("usedMinutes"),
                subjective_answered_count=metric_map.get(session.id, {}).get("subjectiveAnsweredCount"),
                subjective_total_count=metric_map.get(session.id, {}).get("subjectiveTotalCount"),
            )
            for session in sessions
        ]
    }
