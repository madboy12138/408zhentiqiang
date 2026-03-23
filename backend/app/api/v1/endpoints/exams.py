from collections import defaultdict
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import ExamReviewItem, ExamSession, ExamSessionAnswer, ExamSessionItem, Question, User
from app.services.exam_stats import build_exam_stats_payload, build_session_metric_map, calculate_used_minutes

router = APIRouter()

ALLOWED_EXAM_MODES = {"year_full"}
ALLOWED_REVIEW_STATUSES = {"pending", "understood", "weak"}
ALLOWED_REVIEW_SCOPES = {"reviewable", "all", "wrong_only"}
SUBJECT_LABELS = {
    "ds": "数据结构",
    "co": "计算机组成原理",
    "os": "操作系统",
    "cn": "计算机网络",
}


class CreateExamSessionPayload(BaseModel):
    mode: str = Field(default="year_full")
    year: int = Field(..., ge=2000, le=2100)
    durationMinutes: int = Field(default=180, ge=30, le=300)


class SaveExamAnswerPayload(BaseModel):
    selectedOption: str = Field(default="")
    subjectiveAnswer: str = Field(default="")
    isMarked: bool = Field(default=False)


class UpdateExamReviewPayload(BaseModel):
    reviewStatus: str = Field(default="pending")


def now_utc() -> datetime:
    return datetime.now(UTC)


def as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def serialize_exam_session(
    session: ExamSession,
    *,
    used_minutes: int | None = None,
    subjective_answered_count: int | None = None,
    subjective_total_count: int | None = None,
) -> dict:
    resolved_used_minutes = used_minutes
    if resolved_used_minutes is None:
        finished_at = session.submitted_at if session.status != "in_progress" else now_utc()
        resolved_used_minutes = calculate_used_minutes(
            session.started_at,
            finished_at,
            session.duration_minutes if session.status == "expired" else 0,
        )
    return {
        "id": session.id,
        "mode": session.mode,
        "year": session.year,
        "status": session.status,
        "durationMinutes": session.duration_minutes,
        "startedAt": as_utc(session.started_at),
        "expiresAt": as_utc(session.expires_at),
        "submittedAt": as_utc(session.submitted_at),
        "objectiveScore": session.objective_score,
        "objectiveTotalScore": session.objective_total_score,
        "usedMinutes": int(resolved_used_minutes or 0),
        "subjectiveAnsweredCount": int(subjective_answered_count or 0),
        "subjectiveTotalCount": int(subjective_total_count or 0),
    }


def serialize_question(question: Question) -> dict:
    return {
        "id": question.id,
        "dbId": question.id,
        "questionUid": question.question_uid,
        "year": question.year,
        "questionId": question.question_id,
        "type": question.type,
        "subject": question.subject,
        "title": question.title,
        "stem": question.stem,
        "analysis": question.analysis,
        "pointIds": question.point_ids,
        "options": question.options,
        "answer": question.answer,
        "subQuestions": question.sub_questions,
    }


def serialize_exam_item(item: ExamSessionItem, question: Question | None) -> dict:
    payload = {
        "questionUid": item.question_uid,
        "year": item.year,
        "questionId": item.question_id,
        "orderNo": item.order_no,
        "subject": item.subject,
        "subjectLabel": SUBJECT_LABELS.get(item.subject, item.subject.upper()),
        "type": item.question_type,
        "score": item.score,
    }
    if question:
        payload.update(serialize_question(question))
        payload["orderNo"] = item.order_no
        payload["score"] = item.score
    return payload


def serialize_exam_answer(answer: ExamSessionAnswer) -> dict:
    return {
        "questionUid": answer.question_uid,
        "selectedOption": answer.selected_option,
        "subjectiveAnswer": answer.subjective_answer,
        "isMarked": answer.is_marked,
        "savedAt": as_utc(answer.saved_at),
        "isCorrect": answer.is_correct,
        "scoreAwarded": answer.score_awarded,
    }


def serialize_exam_review_item(
    review_item: ExamReviewItem | None,
    question: Question,
    answer: ExamSessionAnswer | None,
    default_review_status: str = "pending",
) -> dict:
    normalized_selected_option = answer.selected_option if answer else ""
    normalized_review_status = review_item.review_status if review_item else default_review_status
    normalized_subjective_answer = answer.subjective_answer if answer else ""
    reference_answer = str(question.answer or "").strip()
    if not reference_answer and isinstance(question.sub_questions, list):
        reference_bits = []
        for index, sub_question in enumerate(question.sub_questions, start=1):
            if not isinstance(sub_question, dict):
                continue
            sub_answer = str(sub_question.get("answer") or "").strip()
            if not sub_answer:
                continue
            label = sub_question.get("id") or index
            reference_bits.append(f"{label}. {sub_answer}")
        reference_answer = "\n".join(reference_bits).strip()
    return {
        "questionUid": question.question_uid,
        "year": question.year,
        "questionId": question.question_id,
        "subject": question.subject,
        "subjectLabel": SUBJECT_LABELS.get(question.subject, question.subject.upper()),
        "pointIds": question.point_ids,
        "title": question.title,
        "type": question.type,
        "stem": question.stem,
        "analysis": question.analysis,
        "options": question.options,
        "correctAnswer": question.answer,
        "selectedOption": normalized_selected_option,
        "subjectiveAnswer": normalized_subjective_answer,
        "referenceAnswer": reference_answer,
        "subQuestions": question.sub_questions,
        "reviewStatus": normalized_review_status,
        "reviewedAt": as_utc(review_item.reviewed_at) if review_item else None,
    }


def resolve_session_or_404(db: Session, session_id: int, user: User) -> ExamSession:
    session = db.scalar(select(ExamSession).where(ExamSession.id == session_id, ExamSession.user_id == user.id))
    if not session:
        raise HTTPException(status_code=404, detail="考试不存在")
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
        raise HTTPException(status_code=404, detail="考试题目不存在")

    question = db.scalar(select(Question).where(Question.question_uid == question_uid))
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")

    return item, question


def normalize_review_scope(scope: str | None) -> str:
    normalized_scope = str(scope or "").strip() or "reviewable"
    if normalized_scope not in ALLOWED_REVIEW_SCOPES:
        raise HTTPException(status_code=400, detail="复盘视图无效")
    return normalized_scope


def get_reviewable_exam_items(
    db: Session,
    session: ExamSession,
    scope: str = "reviewable",
) -> tuple[list[dict], dict]:
    normalized_scope = normalize_review_scope(scope)
    items = db.scalars(
        select(ExamSessionItem).where(ExamSessionItem.session_id == session.id).order_by(ExamSessionItem.order_no.asc())
    ).all()
    answers = db.scalars(select(ExamSessionAnswer).where(ExamSessionAnswer.session_id == session.id)).all()
    review_items = db.scalars(select(ExamReviewItem).where(ExamReviewItem.session_id == session.id)).all()
    questions = db.scalars(
        select(Question).where(Question.question_uid.in_([item.question_uid for item in items]))
    ).all()

    answer_map = {answer.question_uid: answer for answer in answers}
    review_item_map = {review_item.question_uid: review_item for review_item in review_items}
    question_map = {question.question_uid: question for question in questions}

    payload_items: list[dict] = []
    for item in items:
        question = question_map.get(item.question_uid)
        if not question:
            continue

        answer = answer_map.get(item.question_uid)
        review_item = review_item_map.get(item.question_uid)
        include_item = True
        default_review_status = "pending"

        if question.type == "choice":
            is_correct = bool(answer and answer.is_correct)
            if normalized_scope == "wrong_only":
                include_item = not is_correct
            elif normalized_scope == "reviewable":
                include_item = not is_correct
            else:
                include_item = True
                if is_correct and not review_item:
                    default_review_status = "understood"
        else:
            if normalized_scope == "wrong_only":
                include_item = False

        if not include_item:
            continue

        payload_items.append(
            serialize_exam_review_item(review_item, question, answer, default_review_status=default_review_status)
        )

    summary = {
        "totalReviewItems": len(payload_items),
        "understoodCount": sum(1 for item in payload_items if item["reviewStatus"] == "understood"),
        "weakCount": sum(1 for item in payload_items if item["reviewStatus"] == "weak"),
        "pendingCount": sum(1 for item in payload_items if item["reviewStatus"] == "pending"),
    }

    return payload_items, summary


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
    items = db.scalars(
        select(ExamSessionItem).where(ExamSessionItem.session_id == session.id).order_by(ExamSessionItem.order_no.asc())
    ).all()
    answers = db.scalars(select(ExamSessionAnswer).where(ExamSessionAnswer.session_id == session.id)).all()
    answers_by_uid = {answer.question_uid: answer for answer in answers}
    questions = db.scalars(
        select(Question).where(Question.question_uid.in_([item.question_uid for item in items]))
    ).all()
    questions_by_uid = {question.question_uid: question for question in questions}

    objective_score = 0
    objective_total_score = 0

    for item in items:
        question = questions_by_uid.get(item.question_uid)
        if not question or question.type != "choice":
            continue

        objective_total_score += item.score
        answer = answers_by_uid.get(item.question_uid)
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


def build_exam_detail_payload(db: Session, session: ExamSession) -> dict:
    items = db.scalars(
        select(ExamSessionItem).where(ExamSessionItem.session_id == session.id).order_by(ExamSessionItem.order_no.asc())
    ).all()
    answers = db.scalars(
        select(ExamSessionAnswer).where(ExamSessionAnswer.session_id == session.id).order_by(ExamSessionAnswer.id.asc())
    ).all()
    questions = db.scalars(
        select(Question).where(Question.question_uid.in_([item.question_uid for item in items]))
    ).all()
    question_map = {question.question_uid: question for question in questions}

    return {
        "session": serialize_exam_session(session),
        "items": [serialize_exam_item(item, question_map.get(item.question_uid)) for item in items],
        "answers": [serialize_exam_answer(answer) for answer in answers],
        "serverNow": now_utc(),
    }


@router.post("/sessions")
def create_exam_session(
    payload: CreateExamSessionPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    mode = str(payload.mode or "").strip() or "year_full"
    if mode not in ALLOWED_EXAM_MODES:
        raise HTTPException(status_code=400, detail="暂不支持的考试模式")

    existing = db.scalar(
        select(ExamSession)
        .where(ExamSession.user_id == user.id, ExamSession.status == "in_progress")
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    )
    if existing:
        expire_session_if_needed(db, existing)
        if existing.status == "in_progress":
            raise HTTPException(status_code=409, detail={"message": "已有未完成考试", "sessionId": existing.id})

    questions = db.scalars(
        select(Question).where(Question.year == payload.year).order_by(Question.question_id.asc(), Question.id.asc())
    ).all()
    if not questions:
        raise HTTPException(status_code=404, detail="该年份暂无可用题目")

    started_at = now_utc()
    session = ExamSession(
        user_id=user.id,
        mode=mode,
        year=payload.year,
        status="in_progress",
        duration_minutes=payload.durationMinutes,
        started_at=started_at,
        expires_at=started_at + timedelta(minutes=payload.durationMinutes),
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


@router.get("/sessions/current")
def get_current_exam_session(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    session = db.scalar(
        select(ExamSession)
        .where(ExamSession.user_id == user.id, ExamSession.status == "in_progress")
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    )
    if not session:
        return {"session": None}

    expire_session_if_needed(db, session)
    if session.status != "in_progress":
        return {"session": None}

    return {"session": serialize_exam_session(session)}


@router.get("/sessions/{session_id}")
def get_exam_session_detail(
    session_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    return build_exam_detail_payload(db, session)


@router.put("/sessions/{session_id}/answers/{question_uid}")
def save_exam_answer(
    session_id: int,
    question_uid: str,
    payload: SaveExamAnswerPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status != "in_progress":
        raise HTTPException(status_code=409, detail="考试已结束，不能继续作答")

    _item, question = resolve_session_item_or_404(db, session, question_uid)
    selected_option = str(payload.selectedOption or "").strip().upper()
    subjective_answer = str(payload.subjectiveAnswer or "").strip()

    if question.type == "choice":
        if selected_option:
            option_keys = normalize_choice_option_keys(question)
            if selected_option not in option_keys:
                raise HTTPException(status_code=400, detail="选项无效")
        subjective_answer = ""
    else:
        selected_option = ""
        if len(subjective_answer) > 5000:
            raise HTTPException(status_code=400, detail="主观题答案不能超过 5000 个字符")

    answer = db.scalar(
        select(ExamSessionAnswer).where(
            ExamSessionAnswer.session_id == session.id,
            ExamSessionAnswer.question_uid == question_uid,
        )
    )
    if not answer:
        answer = ExamSessionAnswer(session_id=session.id, question_uid=question_uid)

    answer.selected_option = selected_option
    answer.subjective_answer = subjective_answer
    answer.is_marked = bool(payload.isMarked)
    answer.saved_at = now_utc()
    answer.is_correct = None
    answer.score_awarded = 0
    db.add(answer)
    db.commit()
    db.refresh(answer)

    return {"message": "ok", "savedAt": answer.saved_at, "answer": serialize_exam_answer(answer)}


@router.post("/sessions/{session_id}/submit")
def submit_exam_session(
    session_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status == "submitted":
        return {"message": "submitted", "sessionId": session.id, "status": session.status}
    if session.status == "expired":
        return {"message": "expired", "sessionId": session.id, "status": session.status}

    session = finalize_session(db, session, status="submitted")
    return {"message": "submitted", "sessionId": session.id, "status": session.status}


@router.get("/sessions/{session_id}/result")
def get_exam_session_result(
    session_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status == "in_progress":
        raise HTTPException(status_code=409, detail="考试尚未交卷")

    items = db.scalars(
        select(ExamSessionItem).where(ExamSessionItem.session_id == session.id).order_by(ExamSessionItem.order_no.asc())
    ).all()
    answers = db.scalars(select(ExamSessionAnswer).where(ExamSessionAnswer.session_id == session.id)).all()
    questions = db.scalars(
        select(Question).where(Question.question_uid.in_([item.question_uid for item in items]))
    ).all()
    question_map = {question.question_uid: question for question in questions}
    answer_map = {answer.question_uid: answer for answer in answers}

    subject_summary: dict[str, dict] = defaultdict(
        lambda: {"subject": "", "label": "", "correct": 0, "submitted": 0, "total": 0}
    )
    objective_items: list[dict] = []
    wrong_items: list[dict] = []
    subjective_items: list[dict] = []
    subjective_pending_count = 0
    objective_count = 0
    correct_count = 0

    for item in items:
        question = question_map.get(item.question_uid)
        if not question:
            continue
        bucket = subject_summary[question.subject]
        bucket["subject"] = question.subject
        bucket["label"] = SUBJECT_LABELS.get(question.subject, question.subject.upper())
        bucket["total"] += 1

        answer = answer_map.get(item.question_uid)
        if question.type == "choice":
            objective_count += 1
            if answer and answer.selected_option:
                bucket["submitted"] += 1
            status = "correct" if answer and answer.is_correct else ("wrong" if answer and answer.selected_option else "unanswered")
            objective_items.append(
                {
                    "questionUid": item.question_uid,
                    "year": item.year,
                    "questionId": item.question_id,
                    "subject": question.subject,
                    "subjectLabel": SUBJECT_LABELS.get(question.subject, question.subject.upper()),
                    "title": question.title,
                    "selectedOption": answer.selected_option if answer else "",
                    "correctAnswer": question.answer,
                    "status": status,
                }
            )
            if answer and answer.is_correct:
                bucket["correct"] += 1
                correct_count += 1
            else:
                wrong_items.append(
                    {
                        "questionUid": item.question_uid,
                        "year": item.year,
                        "questionId": item.question_id,
                        "subject": question.subject,
                        "title": question.title,
                        "selectedOption": answer.selected_option if answer else "",
                        "correctAnswer": question.answer,
                    }
                )
            continue

        if answer and answer.subjective_answer:
            bucket["submitted"] += 1
        subjective_pending_count += 1
        subjective_items.append(
            {
                "questionUid": item.question_uid,
                "year": item.year,
                "questionId": item.question_id,
                "subject": question.subject,
                "subjectLabel": SUBJECT_LABELS.get(question.subject, question.subject.upper()),
                "title": question.title,
                "subjectiveAnswer": answer.subjective_answer if answer else "",
            }
        )

    summary = {
        "objectiveAccuracy": round((correct_count / objective_count) * 100, 1) if objective_count else 0,
        "subjectivePendingCount": subjective_pending_count,
        "reviewableCount": len(wrong_items) + len(subjective_items),
    }

    return {
        "session": serialize_exam_session(session),
        "summary": summary,
        "subjects": list(subject_summary.values()),
        "objectiveItems": objective_items,
        "wrongItems": wrong_items,
        "subjectiveItems": subjective_items,
    }


@router.get("/sessions/{session_id}/review")
def get_exam_session_review(
    session_id: int,
    scope: str = Query(default="reviewable"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status == "in_progress":
        raise HTTPException(status_code=409, detail="考试尚未交卷，暂不能复盘")

    items, summary = get_reviewable_exam_items(db, session, scope=scope)
    return {
        "session": serialize_exam_session(session),
        "summary": summary,
        "items": items,
    }


@router.put("/sessions/{session_id}/review/{question_uid}")
def update_exam_review_item(
    session_id: int,
    question_uid: str,
    payload: UpdateExamReviewPayload,
    scope: str = Query(default="reviewable"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status == "in_progress":
        raise HTTPException(status_code=409, detail="考试尚未交卷，暂不能更新复盘状态")

    review_status = str(payload.reviewStatus or "").strip() or "pending"
    if review_status not in ALLOWED_REVIEW_STATUSES:
        raise HTTPException(status_code=400, detail="复盘状态无效")

    items, _summary = get_reviewable_exam_items(db, session, scope=scope)
    target_item = next((item for item in items if item["questionUid"] == question_uid), None)
    if not target_item:
        raise HTTPException(status_code=404, detail="复盘题目不存在")

    review_item = db.scalar(
        select(ExamReviewItem).where(
            ExamReviewItem.session_id == session.id,
            ExamReviewItem.question_uid == question_uid,
        )
    )
    if not review_item:
        review_item = ExamReviewItem(session_id=session.id, question_uid=question_uid)

    review_item.review_status = review_status
    review_item.reviewed_at = now_utc() if review_status != "pending" else None
    db.add(review_item)
    db.commit()

    items, summary = get_reviewable_exam_items(db, session, scope=scope)
    updated_item = next((item for item in items if item["questionUid"] == question_uid), None)
    if not updated_item:
        raise HTTPException(status_code=404, detail="复盘题目不存在")

    return {
        "message": "ok",
        "item": updated_item,
        "summary": summary,
    }


@router.get("/history")
def list_exam_history(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    sessions = db.scalars(
        select(ExamSession).where(ExamSession.user_id == user.id).order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    ).all()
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


@router.get("/stats/yearly")
def get_exam_yearly_stats(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return build_exam_stats_payload(db, user.id)
