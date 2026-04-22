from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Header, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import CurrentUser, get_current_user
from app.db.session import get_db
from app.services.thread_service import (
    build_thread_stream,
    create_or_get_thread,
    serialize_thread,
)
from app.services.stream_service import iter_thread_stream

router = APIRouter()


class ThreadCreateRef(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    plan_task_id: UUID | None = None


class ThreadCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    kind: Literal["home", "practice", "review"] = "home"
    client: str | None = None
    parent_thread_id: UUID | None = None
    ref: ThreadCreateRef | None = None


class ThreadResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    user_id: int
    kind: str
    parent_thread_id: str | None = None
    title: str | None = None
    created_at: datetime | None = None


@router.post("/threads", response_model=ThreadResponse)
def create_thread(
    payload: ThreadCreateRequest = Body(default_factory=ThreadCreateRequest),
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ThreadResponse:
    thread = create_or_get_thread(
        db,
        user_id=current_user.user_id,
        kind=payload.kind,
        client=payload.client,
        parent_thread_id=payload.parent_thread_id,
        ref=payload.ref.model_dump(mode="json") if payload.ref else None,
    )
    return ThreadResponse(**serialize_thread(thread))


@router.get("/threads/{thread_id}/stream")
def stream_thread(
    thread_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
):
    parsed_last_event_id = None
    if last_event_id is not None:
        try:
            parsed_last_event_id = int(last_event_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "invalid_last_event_id", "message": "无效的 Last-Event-ID"},
            ) from exc

    events = build_thread_stream(
        db,
        thread_id=thread_id,
        user_id=current_user.user_id,
        last_event_id=parsed_last_event_id,
    )
    return StreamingResponse(
        iter_thread_stream(
            thread_id=thread_id,
            initial_events=events,
            heartbeat_seconds=int(settings.sse_heartbeat_seconds),
            poll_interval_seconds=float(settings.sse_poll_interval_seconds),
        ),
        media_type="text/event-stream",
    )
