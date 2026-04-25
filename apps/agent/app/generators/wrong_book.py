from __future__ import annotations

from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.cards.contracts import CardOrigin
from app.cards.wrong_book_card import WRONG_BOOK_CARD_TYPE, WRONG_BOOK_CARD_VERSION
from app.orchestrator.nodes.guard import validate_card_part, validate_card_patch
from app.orchestrator.origin_assembler import OriginAssembler


WrongBookCardState = Literal["active", "dismissed"]


class WrongBookInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    due_today_count: int = Field(ge=0)
    total_open_count: int = Field(ge=0)
    recent_added_count: int = Field(default=0, ge=0)
    due_item_ids: list[str] = Field(default_factory=list)
    origin: CardOrigin | None = None

    @property
    def state(self) -> WrongBookCardState:
        return "active" if self.total_open_count > 0 else "dismissed"


class WrongBookPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    due_today_count: int = Field(ge=0)
    total_open_count: int = Field(ge=0)
    recent_added_count: int = Field(default=0, ge=0)


class WrongBookAction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action_id: Literal["start_review"]
    label: str
    kind: Literal["primary"] = "primary"
    handler: Literal["server"] = "server"


class WrongBookCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["card"] = "card"
    card_id: str = Field(default_factory=lambda: str(uuid4()))
    card_type: Literal["wrong_book_card"] = WRONG_BOOK_CARD_TYPE
    card_version: Literal["1.0"] = WRONG_BOOK_CARD_VERSION
    state: WrongBookCardState
    payload: WrongBookPayload
    actions: list[WrongBookAction]
    meta: dict
    origin: CardOrigin


class WrongBookGenerator:
    def generate_card(self, data: WrongBookInput) -> dict:
        card = WrongBookCard(
            state=data.state,
            payload=self.payload(data),
            actions=self.actions(data.state),
            meta={"source": "system", "journey": "journey_6_wrong_review"},
            origin=data.origin or OriginAssembler.for_wrong_book(
                due_item_ids=list(data.due_item_ids),
                due_today_count=data.due_today_count,
            ),
        )
        return self._validated(card)

    def generate_patch(self, data: WrongBookInput, *, current_card: dict | None = None) -> dict:
        origin = data.origin or OriginAssembler.for_wrong_book(
            due_item_ids=list(data.due_item_ids),
            due_today_count=data.due_today_count,
        )
        patch = {
            "state": data.state,
            "payload": self.payload(data).model_dump(mode="json"),
            "actions": [action.model_dump(mode="json") for action in self.actions(data.state)],
            "origin": origin.model_dump(mode="json", exclude_none=True),
        }
        if current_card is not None:
            validate_card_patch(current_card, patch)
        return patch

    @staticmethod
    def payload(data: WrongBookInput) -> WrongBookPayload:
        return WrongBookPayload(
            due_today_count=int(data.due_today_count or 0),
            total_open_count=int(data.total_open_count or 0),
            recent_added_count=max(int(data.recent_added_count or 0), 0),
        )

    @staticmethod
    def actions(state: WrongBookCardState) -> list[WrongBookAction]:
        if state != "active":
            return []
        return [
            WrongBookAction(
                action_id="start_review",
                label="开始复习",
                kind="primary",
                handler="server",
            )
        ]

    @staticmethod
    def _validated(card: WrongBookCard) -> dict:
        data = card.model_dump(mode="json")
        validate_card_part(data)
        return data
