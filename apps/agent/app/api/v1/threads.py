from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Header, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import api_error
from app.core.feature_flags import agent_runtime_v2_enabled
from app.core.security import CurrentUser, get_current_user
from app.db.session import get_db
from app.models import Thread
from app.services import background_tasks, turn_cancellation
from app.services.inline.cache import cache_inline_response, get_cached_inline_response
from app.services.inline.context import load_context_snapshot
from app.services.inline.thread_io import (
    create_or_get_home_inline_thread,
    extract_inline_client_meta,
    extract_inline_text,
    has_in_progress_turn,
    write_user_message,
)
from app.services.home_context_service import build_home_context_snapshot
from app.services.inline_service import (
    run_inline_streaming_turn,
    run_orchestrated_turn,
    run_turn_with_failure_guard,
)
from app.services.agent_runtime_service import run_agent_runtime_v2_turn
from app.services.onboarding import run_onboarding_turn
from app.services.onboarding_service import derive_onboarding_stage
from app.services.plan.autopilot import handle_autopilot_control_intent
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


class InlineMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    role: Literal["user"] = "user"
    content: list[dict]
    idempotency_key: UUID | None = None


class InlineMessageResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    message_id: str
    thread_id: str


class TurnCancelResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    thread_id: str
    cancelled: bool


def _resolve_idempotency_key(header_value: str | None, body_value: UUID | None) -> UUID | None:
    raw_header = str(header_value or "").strip()
    if raw_header:
        try:
            return UUID(raw_header)
        except ValueError as exc:
            raise api_error(status.HTTP_400_BAD_REQUEST, "invalid_request", "Idempotency-Key 无效") from exc
    return body_value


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


@router.post("/threads/{thread_id}/inline", response_model=ThreadResponse)
def create_home_inline_thread(
    thread_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ThreadResponse:
    try:
        thread = create_or_get_home_inline_thread(
            db,
            user_id=current_user.user_id,
            parent_thread_id=thread_id,
        )
        db.commit()
        db.refresh(thread)
        return ThreadResponse(**serialize_thread(thread))
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise api_error(status.HTTP_500_INTERNAL_SERVER_ERROR, "server_error", "创建 Agent 对话失败，请稍后重试") from exc


@router.post("/threads/{thread_id}/messages", response_model=InlineMessageResponse)
def post_inline_message(
    thread_id: UUID,
    payload: InlineMessageRequest = Body(...),
    idempotency_header: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InlineMessageResponse:
    key = _resolve_idempotency_key(idempotency_header, payload.idempotency_key)
    try:
        cached = get_cached_inline_response(db, user_id=current_user.user_id, key=key)
        if cached is not None:
            db.rollback()
            return InlineMessageResponse(**cached)

        thread = db.scalar(
            select(Thread)
            .where(and_(Thread.id == thread_id, Thread.user_id == current_user.user_id))
            .with_for_update()
        )
        if thread is None:
            raise api_error(status.HTTP_404_NOT_FOUND, "thread_not_found", "会话不存在")
        if thread.kind not in ("inline", "home"):
            raise api_error(status.HTTP_409_CONFLICT, "thread_kind_invalid", "当前会话不支持自由追问")
        if has_in_progress_turn(db, thread_id=thread.id):
            raise api_error(status.HTTP_409_CONFLICT, "inline_turn_in_progress", "上一轮回复尚未结束")

        text = extract_inline_text(payload.content)
        client_meta = extract_inline_client_meta(payload.content)
        if thread.kind == "home":
            context_snapshot = build_home_context_snapshot(db, user_id=current_user.user_id)
            context_snapshot["parent_thread_id"] = str(thread.id)
            context_snapshot["card_id"] = "home_sticky_composer"
            context_snapshot["source"] = "home"
            is_home_origin_inline = True
        else:
            context_snapshot = load_context_snapshot(db, thread_id=thread.id)
            is_home_origin_inline = str(context_snapshot.get("source") or "") == "home"
        user_message = write_user_message(
            db,
            thread=thread,
            text=text,
            context_snapshot=context_snapshot,
            client_meta=client_meta,
        )
        response = {"message_id": str(user_message.id), "thread_id": str(thread.id)}
        cache_inline_response(db, user_id=current_user.user_id, key=key, response=response)
        handled_autopilot_control = (
            thread.kind == "home"
            and handle_autopilot_control_intent(
                db,
                user_id=current_user.user_id,
                thread=thread,
                text=text,
            )
        )
        if thread.kind == "home":
            stage = derive_onboarding_stage(db, user_id=current_user.user_id)
            if stage.name != "completed":
                runner = run_onboarding_turn
            elif agent_runtime_v2_enabled():
                runner = run_agent_runtime_v2_turn
            else:
                runner = run_orchestrated_turn
        else:
            runner = run_orchestrated_turn if is_home_origin_inline else run_inline_streaming_turn
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise api_error(status.HTTP_500_INTERNAL_SERVER_ERROR, "server_error", "发送消息失败，请稍后重试") from exc

    if not handled_autopilot_control:
        background_tasks.submit(
            lambda: run_turn_with_failure_guard(
                runner=runner,
                thread_id=thread_id,
                user_id=current_user.user_id,
                user_message_id=user_message.id,
            )
        )
    return InlineMessageResponse(**response)


@router.post("/threads/{thread_id}/turns:cancel", response_model=TurnCancelResponse)
def cancel_inline_turn(
    thread_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TurnCancelResponse:
    thread = db.scalar(
        select(Thread).where(and_(Thread.id == thread_id, Thread.user_id == current_user.user_id))
    )
    if thread is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "thread_not_found", "会话不存在")
    if thread.kind not in ("inline", "home"):
        raise api_error(status.HTTP_409_CONFLICT, "thread_kind_invalid", "当前会话不支持取消回复")
    if not has_in_progress_turn(db, thread_id=thread.id):
        raise api_error(status.HTTP_409_CONFLICT, "no_in_progress_turn", "当前没有正在进行的回复")
    cancelled = turn_cancellation.request_cancel(thread.id)
    return TurnCancelResponse(thread_id=str(thread.id), cancelled=bool(cancelled))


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
