from __future__ import annotations

import time
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import AGENT_CONVERSATION_TASK, llm_task_model, settings
from app.core.errors import api_error
from app.core.security import CurrentUser, get_current_user
from app.services import deepseek


router = APIRouter()

SELECTION_TEXT_MAX_CHARS = 1200
SURROUNDING_TEXT_MAX_CHARS = 2400
QUESTION_MAX_CHARS = 300


def _truncate_text(value: Any, max_chars: int) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= max_chars:
        return text
    return text[:max_chars]


class SnippetQuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    thread_id: UUID | None = None
    card_id: str = Field(min_length=1, max_length=128)
    card_type: str = Field(min_length=1, max_length=64)
    selection_text: str = Field(min_length=1)
    surrounding_text: str | None = None
    question: str | None = None

    @field_validator("selection_text", mode="before")
    @classmethod
    def truncate_selection(cls, value: Any) -> str:
        return _truncate_text(value, SELECTION_TEXT_MAX_CHARS)

    @field_validator("surrounding_text", mode="before")
    @classmethod
    def truncate_surrounding(cls, value: Any) -> str:
        return _truncate_text(value, SURROUNDING_TEXT_MAX_CHARS)

    @field_validator("question", mode="before")
    @classmethod
    def truncate_question(cls, value: Any) -> str:
        return _truncate_text(value, QUESTION_MAX_CHARS)


class SnippetQuestionResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    answer_md: str
    model: str
    latency_ms: int


def _messages(payload: SnippetQuestionRequest) -> list[dict[str, str]]:
    question = payload.question or "请解释这段内容，并指出它和当前卡片的关系。"
    return [
        {
            "role": "system",
            "content": (
                "You answer a selected snippet inside a 408 exam learning card. "
                "Be concise, factual, and do not claim that data was saved. "
                "Return JSON only: {\"answer_md\": string}."
            ),
        },
        {
            "role": "user",
            "content": (
                f"card_id: {payload.card_id}\n"
                f"card_type: {payload.card_type}\n"
                f"thread_id: {payload.thread_id or ''}\n"
                f"selected text:\n{payload.selection_text}\n\n"
                f"surrounding text:\n{payload.surrounding_text or ''}\n\n"
                f"user question:\n{question}"
            ),
        },
    ]


@router.post("/agent/snippet-question", response_model=SnippetQuestionResponse)
async def post_snippet_question(
    payload: SnippetQuestionRequest = Body(...),
    _current_user: CurrentUser = Depends(get_current_user),
) -> SnippetQuestionResponse:
    started = time.perf_counter()
    model = llm_task_model(AGENT_CONVERSATION_TASK)
    try:
        result = await deepseek.chat_completion_json(
            messages=_messages(payload),
            timeout_seconds=int(settings.inline_llm_timeout_seconds),
            temperature=0.2,
            model=model,
            response_format={"type": "json_object"},
            task=AGENT_CONVERSATION_TASK,
        )
    except deepseek.DeepSeekError as exc:
        status_code = status.HTTP_504_GATEWAY_TIMEOUT if exc.code in {"timeout", "idle_timeout"} else status.HTTP_502_BAD_GATEWAY
        raise api_error(status_code, exc.code, exc.message) from exc

    answer_md = str(result.get("answer_md") or "").strip()
    if not answer_md:
        raise api_error(status.HTTP_502_BAD_GATEWAY, "invalid_llm_response", "AI 暂时没有返回可展示的回答")

    return SnippetQuestionResponse(
        answer_md=answer_md,
        model=model,
        latency_ms=max(round((time.perf_counter() - started) * 1000), 0),
    )
