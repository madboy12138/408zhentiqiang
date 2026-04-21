from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import delete, inspect, select
from sqlalchemy.orm import Session

from app.cards.self_assessment import SelfAssessmentSubmitPayload
from app.core.config import settings
from app.models import IdempotencyKey, Message, Thread, ThreadEvent
from app.services.handlers import handle_self_assessment_submit


HTTP_422 = 422


@dataclass(frozen=True)
class CardActionCommand:
    card_id: UUID
    action_id: str
    payload: dict
    idempotency_key: UUID


@dataclass(frozen=True)
class LocatedCard:
    message: Message
    card: dict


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


def _validate_self_assessment_payload(payload: dict) -> SelfAssessmentSubmitPayload:
    try:
        return SelfAssessmentSubmitPayload.model_validate(payload)
    except ValidationError as exc:
        raise _error(
            HTTP_422,
            "schema_invalid",
            "自评提交内容不合法",
            field=_validation_field(exc),
        ) from exc


def _iter_card_parts(message: Message):
    for part in message.content or []:
        if isinstance(part, dict) and part.get("type") == "card":
            yield part


def _find_owned_card(db: Session, *, user_id: int, card_id: UUID) -> LocatedCard:
    card_id_text = str(card_id)
    messages = db.scalars(
        select(Message)
        .where(Message.user_id == user_id)
        .order_by(Message.created_at.asc())
        .with_for_update()
    ).all()
    for message in messages:
        for part in _iter_card_parts(message):
            if str(part.get("card_id") or "") == card_id_text:
                return LocatedCard(message=message, card=part)

    raise _error(
        status.HTTP_404_NOT_FOUND,
        "card_not_found",
        "卡片不存在或不属于当前用户",
    )


def _merge_card_patch(card: dict, patch: dict) -> dict:
    next_card = {**card}
    for key, value in patch.items():
        if key == "payload" and isinstance(value, dict):
            current_payload = next_card.get("payload")
            if not isinstance(current_payload, dict):
                current_payload = {}
            next_card["payload"] = {**current_payload, **value}
            continue
        next_card[key] = value
    return next_card


def _patch_message_card(message: Message, *, card_id: UUID, patch: dict) -> dict:
    card_id_text = str(card_id)
    next_content = []
    patched_card: dict | None = None

    for part in message.content or []:
        if isinstance(part, dict) and part.get("type") == "card" and str(part.get("card_id") or "") == card_id_text:
            patched_card = _merge_card_patch(part, patch)
            next_content.append(patched_card)
        else:
            next_content.append(part)

    if patched_card is None:
        raise _error(status.HTTP_404_NOT_FOUND, "card_not_found", "卡片不存在或不属于当前用户")

    message.content = next_content
    return patched_card


def _append_card_update_event(
    db: Session,
    *,
    message: Message,
    card_id: UUID,
    patch: dict,
) -> None:
    thread = db.scalar(select(Thread).where(Thread.id == message.thread_id).with_for_update())
    if thread is None:
        raise _error(status.HTTP_404_NOT_FOUND, "card_not_found", "卡片所属线程不存在")

    next_seq = int(thread.last_event_seq or 0) + 1
    updated_at = _now().isoformat()
    db.add(
        ThreadEvent(
            thread_id=thread.id,
            seq=next_seq,
            message_id=message.id,
            event_name="card.update",
            payload={
                "card_id": str(card_id),
                "patch": patch,
                "updated_at": updated_at,
            },
        )
    )
    thread.last_event_seq = next_seq
    db.flush()


def _execute_self_assessment_submit(
    db: Session,
    *,
    user_id: int,
    command: CardActionCommand,
) -> dict:
    if settings.agent_force_action_error == "self_assessment.submit":
        raise RuntimeError("forced self_assessment.submit error")

    payload = _validate_self_assessment_payload(command.payload)
    result = handle_self_assessment_submit(db, user_id=user_id, payload=payload)
    response = {
        "card_id": str(command.card_id),
        "action_id": command.action_id,
        "status": "ok",
        "result": result.response_result,
    }
    return response, {
        "state": "completed",
        "payload": result.completed_payload,
        "actions": [],
    }


def _execute_uncached_card_action(
    db: Session,
    *,
    user_id: int,
    command: CardActionCommand,
) -> dict:
    located = _find_owned_card(db, user_id=user_id, card_id=command.card_id)
    card = located.card
    card_type = str(card.get("card_type") or "")
    state = str(card.get("state") or "")

    if card_type != "self_assessment" or command.action_id != "submit":
        raise _error(HTTP_422, "unknown_action", "未知卡片操作")

    if state != "active":
        raise _error(status.HTTP_409_CONFLICT, "card_state_invalid", "当前卡片状态不允许提交")

    actions = card.get("actions") if isinstance(card.get("actions"), list) else []
    if not any(action.get("action_id") == "submit" for action in actions if isinstance(action, dict)):
        raise _error(HTTP_422, "unknown_action", "未知卡片操作")

    response, patch = _execute_self_assessment_submit(db, user_id=user_id, command=command)
    _patch_message_card(located.message, card_id=command.card_id, patch=patch)
    _append_card_update_event(db, message=located.message, card_id=command.card_id, patch=patch)
    return response


def execute_card_action(
    db: Session,
    *,
    user_id: int,
    command: CardActionCommand,
) -> tuple[int, dict]:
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

        response = _execute_uncached_card_action(db, user_id=user_id, command=command)
        db.add(
            IdempotencyKey(
                key=command.idempotency_key,
                user_id=user_id,
                action="self_assessment.submit",
                response_json=response,
                status_code=200,
                expires_at=now + timedelta(seconds=int(settings.idempotency_ttl_seconds)),
            )
        )
        db.commit()
        return 200, response
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise _server_error() from exc


def cleanup_expired_idempotency_keys(db: Session) -> None:
    bind = db.get_bind()
    schema = IdempotencyKey.__table__.schema
    schema_translate_map = bind._execution_options.get("schema_translate_map", {})
    translated_schema = schema_translate_map.get(schema, schema)
    if not inspect(bind).has_table(IdempotencyKey.__tablename__, schema=translated_schema):
        return

    db.execute(delete(IdempotencyKey).where(IdempotencyKey.expires_at < _now()))
    db.commit()
