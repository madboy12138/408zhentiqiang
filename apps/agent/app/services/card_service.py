from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import delete, inspect, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import IdempotencyKey, Thread
from app.services.handlers import resolve
from app.services.handlers.base import CardActionContext
from app.services.thread_events import (
    append_card_update_event,
    emit_assistant_message,
    find_latest_card_by_type,
    find_owned_card,
    patch_message_card,
)


HTTP_422 = 422


@dataclass(frozen=True)
class CardActionCommand:
    card_id: UUID
    action_id: str
    payload: dict
    idempotency_key: UUID


def _now() -> datetime:
    return datetime.now(UTC)


def _error(status_code: int, code: str, message: str, *, field: str | None = None) -> HTTPException:
    detail = {"code": code, "message": message}
    if field:
        detail["field"] = field
    return HTTPException(status_code=status_code, detail=detail)


def _server_error() -> HTTPException:
    return _error(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "server_error",
        "卡片操作失败，请稍后重试",
    )


def _normalize_expires_at(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _validation_field(exc: ValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "payload"
    loc = errors[0].get("loc") or ("payload",)
    return ".".join(str(part) for part in loc)


def _assert_action_visible(card: dict, action_id: str) -> None:
    actions = card.get("actions") if isinstance(card.get("actions"), list) else []
    if not any(action.get("action_id") == action_id for action in actions if isinstance(action, dict)):
        raise _error(HTTP_422, "unknown_action", "未知卡片操作")


def _execute_uncached_card_action(
    db: Session,
    *,
    user_id: int,
    command: CardActionCommand,
) -> tuple[dict, str, callable | None]:
    located = find_owned_card(db, user_id=user_id, card_id=command.card_id)
    card = located.card
    card_type = str(card.get("card_type") or "")
    state = str(card.get("state") or "")
    handler = resolve(card_type, command.action_id)
    if handler is None:
        raise _error(HTTP_422, "unknown_action", "未知卡片操作")
    if state not in handler.allowed_states:
        raise _error(status.HTTP_409_CONFLICT, "card_state_invalid", "当前卡片状态不允许提交")

    _assert_action_visible(card, command.action_id)
    result = handler.handle(
        db,
        context=CardActionContext(
            user_id=user_id,
            card_id=str(command.card_id),
            thread_id=located.message.thread_id,
            card=card,
        ),
        payload=command.payload,
    )

    if result.card_patch is not None:
        patch_message_card(located.message, card_id=command.card_id, patch=result.card_patch)
        append_card_update_event(db, message=located.message, card_id=command.card_id, patch=result.card_patch)

    for card_type_to_patch, patch in result.follow_up_card_type_patches:
        follow_up = find_latest_card_by_type(db, user_id=user_id, card_type=card_type_to_patch)
        if follow_up is None:
            continue
        follow_up_card_id = UUID(str(follow_up.card["card_id"]))
        patch_message_card(follow_up.message, card_id=follow_up_card_id, patch=patch)
        append_card_update_event(db, message=follow_up.message, card_id=follow_up_card_id, patch=patch)

    thread = db.scalar(select(Thread).where(Thread.id == located.message.thread_id).with_for_update())
    if thread is None:
        raise _error(status.HTTP_404_NOT_FOUND, "thread_not_found", "线程不存在")
    for content in result.follow_up_messages:
        emit_assistant_message(db, thread=thread, content=content)

    response = {
        "card_id": str(command.card_id),
        "action_id": command.action_id,
        "status": "ok",
        "result": result.response_result,
    }
    return response, result.idempotency_action, result.post_commit


def execute_card_action(
    db: Session,
    *,
    user_id: int,
    command: CardActionCommand,
) -> tuple[int, dict]:
    post_commit = None
    try:
        now = _now()
        cached = db.scalar(select(IdempotencyKey).where(IdempotencyKey.key == command.idempotency_key).with_for_update())
        if cached is not None:
            if int(cached.user_id) != int(user_id):
                raise _error(
                    HTTP_422,
                    "idempotency_key_user_mismatch",
                    "幂等键不属于当前用户",
                )
            if _normalize_expires_at(cached.expires_at) > now:
                db.rollback()
                return int(cached.status_code), cached.response_json
            db.delete(cached)
            db.flush()

        response, action_name, post_commit = _execute_uncached_card_action(db, user_id=user_id, command=command)
        db.add(
            IdempotencyKey(
                key=command.idempotency_key,
                user_id=user_id,
                action=action_name,
                response_json=response,
                status_code=200,
                expires_at=now + timedelta(seconds=int(settings.idempotency_ttl_seconds)),
            )
        )
        db.commit()
    except ValidationError as exc:
        db.rollback()
        raise _error(HTTP_422, "schema_invalid", "提交内容不合法", field=_validation_field(exc)) from exc
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise _server_error() from exc

    if post_commit is not None:
        post_commit()
    return 200, response


def cleanup_expired_idempotency_keys(db: Session) -> None:
    bind = db.get_bind()
    schema = IdempotencyKey.__table__.schema
    schema_translate_map = bind._execution_options.get("schema_translate_map", {})
    translated_schema = schema_translate_map.get(schema, schema)
    if not inspect(bind).has_table(IdempotencyKey.__tablename__, schema=translated_schema):
        return

    db.execute(delete(IdempotencyKey).where(IdempotencyKey.expires_at < _now()))
    db.commit()
