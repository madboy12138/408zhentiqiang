from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import ExamSession, ExamSessionAnswer, ExamSessionItem, Question, User
from app.services.exam_review_service import build_exam_result_payload, get_reviewable_exam_items
from app.services.exam_serializers import now_utc, serialize_exam_answer, serialize_exam_item, serialize_exam_session
from app.services.exam_session_service import (
    build_exam_detail_payload,
    expire_user_in_progress_sessions,
    expire_session_if_needed,
    finalize_session,
    normalize_choice_option_keys,
    resolve_session_item_or_404,
    resolve_session_or_404,
    score_question_item,
)
from app.services.exam_stats import build_exam_stats_payload, build_session_metric_map

router = APIRouter()

ALLOWED_EXAM_MODES = {"year_full"}


class CreateExamSessionPayload(BaseModel):
    mode: str = Field(default="year_full")
    year: int = Field(..., ge=2000, le=2100)
    durationMinutes: int = Field(default=180, ge=30, le=300)


class SaveExamAnswerPayload(BaseModel):
    selectedOption: str = Field(default="")
    subjectiveAnswer: str = Field(default="")
    isMarked: bool = Field(default=False)


@router.post("/sessions")
def create_exam_session(
    payload: CreateExamSessionPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    mode = str(payload.mode or "").strip() or "year_full"
    if mode not in ALLOWED_EXAM_MODES:
        raise HTTPException(status_code=400, detail="暂不支持的考试模式")

    expire_user_in_progress_sessions(db, user.id)
    existing = db.scalar(
        select(ExamSession)
        .where(ExamSession.user_id == user.id, ExamSession.status == "in_progress")
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    )
    if existing and existing.status == "in_progress":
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
    expire_user_in_progress_sessions(db, user.id)
    session = db.scalar(
        select(ExamSession)
        .where(ExamSession.user_id == user.id, ExamSession.status == "in_progress")
        .order_by(ExamSession.started_at.desc(), ExamSession.id.desc())
    )
    if not session:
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
    return build_exam_result_payload(db, session)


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


@router.get("/history")
def list_exam_history(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    expire_user_in_progress_sessions(db, user.id)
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
    expire_user_in_progress_sessions(db, user.id)
    return build_exam_stats_payload(db, user.id)
