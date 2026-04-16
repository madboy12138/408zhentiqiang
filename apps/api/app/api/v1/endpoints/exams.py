from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.error_mapping import to_http_exception
from app.core.security import create_exam_stream_token, decode_exam_stream_token
from app.db.session import get_db
from app.services.exam_review_service import get_exam_result_payload_for_user, get_exam_review_payload_for_user
from app.services.exams import (
    abandon_exam_session_payload,
    create_exam_session,
    expire_user_in_progress_sessions,
    get_current_exam_session_payload,
    get_exam_landing_payload,
    get_exam_session_detail_payload,
    list_exam_history_payload,
    retry_exam_subjective_answer_ocr,
    resolve_session_or_404,
    save_exam_answer,
    submit_exam_session_payload,
    upload_exam_subjective_answer_image,
)
from app.services.exam_streams import stream_exam_events
from app.services.exam_stats import build_exam_stats_payload
from app.services.service_errors import ServiceError
from app.core.config import settings

router = APIRouter()


class CreateExamSessionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    examCode: str = Field(..., min_length=1)
    mode: str = Field(default="year_full")
    year: int = Field(..., ge=2000, le=2100)


class SaveExamAnswerPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selectedOption: str = Field(default="")
    subjectiveAnswer: str = Field(default="")
    subjectiveAnswerMode: str = Field(default="text")
    isMarked: bool = Field(default=False)


class CreateExamStreamTokenPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    examCode: str = Field(..., min_length=1)
    channel: str = Field(..., min_length=1)
    sessionId: int | None = Field(default=None, gt=0)
    year: int | None = Field(default=None, ge=2000, le=2100)


@router.get("/landing")
def get_exam_landing(
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return get_exam_landing_payload(db, user=user, exam_code=examCode)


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
            exam_code=payload.examCode,
            mode=payload.mode,
            year=payload.year,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.get("/sessions/current")
def get_current_exam_session(
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return get_current_exam_session_payload(db, user=user, exam_code=examCode)


@router.get("/sessions/{sessionId}")
def get_exam_session_detail(
    sessionId: int,
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return get_exam_session_detail_payload(db, user=user, exam_code=examCode, session_id=sessionId)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.put("/sessions/{sessionId}/answers/{questionUid}")
def save_exam_answer_endpoint(
    sessionId: int,
    questionUid: str,
    payload: SaveExamAnswerPayload,
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return save_exam_answer(
            db,
            user=user,
            session_id=resolve_session_or_404(db, sessionId, user, examCode).id,
            question_uid=questionUid,
            selected_option=payload.selectedOption,
            subjective_answer=payload.subjectiveAnswer,
            subjective_answer_mode=payload.subjectiveAnswerMode,
            is_marked=payload.isMarked,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/sessions/{sessionId}/answers/{questionUid}/image")
async def upload_exam_subjective_answer_image_endpoint(
    sessionId: int,
    questionUid: str,
    request: Request,
    examCode: str = Query(..., min_length=1),
    file: UploadFile = File(...),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        content = await file.read()
        return upload_exam_subjective_answer_image(
            db,
            user=user,
            session_id=resolve_session_or_404(db, sessionId, user, examCode).id,
            question_uid=questionUid,
            request_base_url=str(request.base_url),
            filename=file.filename,
            content_type=file.content_type,
            content=content,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/sessions/{sessionId}/answers/{questionUid}/ocr/retry")
def retry_exam_subjective_answer_ocr_endpoint(
    sessionId: int,
    questionUid: str,
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return retry_exam_subjective_answer_ocr(
            db,
            user=user,
            session_id=resolve_session_or_404(db, sessionId, user, examCode).id,
            question_uid=questionUid,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/sessions/{sessionId}/abandon")
def abandon_exam_session(
    sessionId: int,
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return abandon_exam_session_payload(
            db,
            user=user,
            session_id=resolve_session_or_404(db, sessionId, user, examCode).id,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/sessions/{sessionId}/submit")
def submit_exam_session(
    sessionId: int,
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return submit_exam_session_payload(
            db,
            user=user,
            session_id=resolve_session_or_404(db, sessionId, user, examCode).id,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.get("/sessions/{sessionId}/result")
def get_exam_session_result(
    sessionId: int,
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return get_exam_result_payload_for_user(
            db,
            user=user,
            session_id=resolve_session_or_404(db, sessionId, user, examCode).id,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.get("/sessions/{sessionId}/review")
def get_exam_session_review(
    sessionId: int,
    examCode: str = Query(..., min_length=1),
    scope: str = Query(default="reviewable"),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return get_exam_review_payload_for_user(
            db,
            user=user,
            session_id=resolve_session_or_404(db, sessionId, user, examCode).id,
            scope=scope,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/streams/token")
def create_exam_stream_token_endpoint(
    payload: CreateExamStreamTokenPayload,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    channel = str(payload.channel or "").strip()
    if channel not in {"session_result", "landing_year"}:
        raise HTTPException(status_code=422, detail="流式订阅类型无效")

    session_id = None
    year = None
    if channel == "session_result":
        session = resolve_session_or_404(db, payload.sessionId or 0, user)
        if session.status == "in_progress":
            raise HTTPException(status_code=409, detail="考试尚未交卷")
        if session.exam_code != payload.examCode:
            raise HTTPException(status_code=422, detail="examCode 与考试会话不匹配")
        session_id = int(session.id)
        year = int(session.year)
    else:
        year = int(payload.year or 0)
        if year <= 0:
            raise HTTPException(status_code=422, detail="年份无效")

    expires_at = datetime.now(UTC) + timedelta(minutes=settings.exam_stream_token_expire_minutes)
    token = create_exam_stream_token(
        user.account,
        user_id=int(user.id),
        channel=channel,
        exam_code=payload.examCode,
        session_id=session_id,
        year=year,
    )
    return {
        "token": token,
        "expiresAt": expires_at,
        "channel": channel,
        "examCode": payload.examCode,
        "sessionId": session_id,
        "year": year,
    }


@router.get("/stream")
def get_exam_stream(
    token: str = Query(..., min_length=1),
) -> StreamingResponse:
    try:
        payload = decode_exam_stream_token(token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    stream = stream_exam_events(
        channel=payload["channel"],
        user_id=int(payload["userId"]),
        exam_code=payload.get("examCode"),
        session_id=payload.get("sessionId"),
        year=payload.get("year"),
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/history")
def list_exam_history(
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return list_exam_history_payload(db, user=user, exam_code=examCode)


@router.get("/stats/yearly")
def get_exam_yearly_stats(
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    expire_user_in_progress_sessions(db, user.id, examCode)
    return build_exam_stats_payload(db, user.id, examCode)
