from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.exam_review_service import get_exam_result_payload_for_user, get_exam_review_payload_for_user
from app.services.exam_session_service import (
    create_exam_session,
    get_current_exam_session_payload,
    get_exam_session_detail_payload,
    list_exam_history_payload,
    save_exam_answer,
    submit_exam_session_payload,
)
from app.services.exam_stats import build_exam_stats_payload
from app.services.exam_session_service import expire_user_in_progress_sessions
from app.services.service_errors import ServiceError

router = APIRouter()


class CreateExamSessionPayload(BaseModel):
    mode: str = Field(default="year_full")
    year: int = Field(..., ge=2000, le=2100)
    durationMinutes: int = Field(default=180, ge=30, le=300)


class SaveExamAnswerPayload(BaseModel):
    selectedOption: str = Field(default="")
    subjectiveAnswer: str = Field(default="")
    isMarked: bool = Field(default=False)


@router.post("/sessions")
def create_exam_session_endpoint(
    payload: CreateExamSessionPayload,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return create_exam_session(
            db,
            user=user,
            mode=payload.mode,
            year=payload.year,
            duration_minutes=payload.durationMinutes,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.get("/sessions/current")
def get_current_exam_session(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return get_current_exam_session_payload(db, user=user)


@router.get("/sessions/{session_id}")
def get_exam_session_detail(
    session_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return get_exam_session_detail_payload(db, user=user, session_id=session_id)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.put("/sessions/{session_id}/answers/{question_uid}")
def save_exam_answer_endpoint(
    session_id: int,
    question_uid: str,
    payload: SaveExamAnswerPayload,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return save_exam_answer(
            db,
            user=user,
            session_id=session_id,
            question_uid=question_uid,
            selected_option=payload.selectedOption,
            subjective_answer=payload.subjectiveAnswer,
            is_marked=payload.isMarked,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/sessions/{session_id}/submit")
def submit_exam_session(
    session_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return submit_exam_session_payload(db, user=user, session_id=session_id)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.get("/sessions/{session_id}/result")
def get_exam_session_result(
    session_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return get_exam_result_payload_for_user(db, user=user, session_id=session_id)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.get("/sessions/{session_id}/review")
def get_exam_session_review(
    session_id: int,
    scope: str = Query(default="reviewable"),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return get_exam_review_payload_for_user(db, user=user, session_id=session_id, scope=scope)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.get("/history")
def list_exam_history(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return list_exam_history_payload(db, user=user)


@router.get("/stats/yearly")
def get_exam_yearly_stats(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    expire_user_in_progress_sessions(db, user.id)
    return build_exam_stats_payload(db, user.id)
