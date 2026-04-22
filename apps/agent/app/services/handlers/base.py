from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.orm import Session


@dataclass(frozen=True)
class CardActionContext:
    user_id: int
    card_id: str
    thread_id: UUID
    card: dict


@dataclass
class HandlerResult:
    response_result: dict
    card_patch: dict | None
    idempotency_action: str
    follow_up_messages: list[list[dict]] = field(default_factory=list)
    follow_up_card_type_patches: list[tuple[str, dict]] = field(default_factory=list)
    post_commit: Callable[[], None] | None = None


class CardActionHandler:
    card_type: str
    action_id: str
    allowed_states: set[str]

    def handle(self, db: Session, *, context: CardActionContext, payload: dict) -> HandlerResult:
        raise NotImplementedError
