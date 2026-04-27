from __future__ import annotations

from app.core.config import AGENT_CONVERSATION_TASK, llm_task_model
from app.api.v1 import snippet as snippet_module
from app.services import deepseek
from tests.helpers import auth_headers


def _payload(**overrides):
    return {
        "thread_id": "11111111-1111-4111-8111-111111111111",
        "card_id": "card-1",
        "card_type": "question_card",
        "selection_text": "单链表只能顺序访问",
        "surrounding_text": "以下哪项是单链表的特点？单链表只能顺序访问。",
        **overrides,
    }


def test_snippet_question_requires_auth(app_client):
    response = app_client.post("/api/v1/agent/snippet-question", json=_payload())

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "missing_token"


def test_snippet_question_rejects_invalid_payload(app_client):
    response = app_client.post(
        "/api/v1/agent/snippet-question",
        json=_payload(selection_text=""),
        headers=auth_headers(),
    )

    assert response.status_code == 422


def test_snippet_question_calls_deepseek_and_returns_answer(app_client, monkeypatch):
    captured: dict = {}

    async def fake_chat_completion_json(**kwargs):
        captured.update(kwargs)
        return {"answer_md": "这段强调单链表访问第 n 个节点时要从头走到目标位置。"}

    monkeypatch.setattr(snippet_module.deepseek, "chat_completion_json", fake_chat_completion_json)

    response = app_client.post(
        "/api/v1/agent/snippet-question",
        json=_payload(selection_text="x" * 1300, surrounding_text="y" * 2600),
        headers=auth_headers(),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["answer_md"].startswith("这段强调")
    expected_model = llm_task_model(AGENT_CONVERSATION_TASK)
    assert body["model"] == expected_model
    assert isinstance(body["latency_ms"], int)
    assert captured["model"] == expected_model
    user_content = captured["messages"][1]["content"]
    assert "x" * snippet_module.SELECTION_TEXT_MAX_CHARS in user_content
    assert "x" * (snippet_module.SELECTION_TEXT_MAX_CHARS + 1) not in user_content
    assert "y" * snippet_module.SURROUNDING_TEXT_MAX_CHARS in user_content


def test_snippet_question_maps_deepseek_failure_to_readable_error(app_client, monkeypatch):
    async def fake_chat_completion_json(**_kwargs):
        raise deepseek.DeepSeekError("timeout", "DeepSeek 请求超时")

    monkeypatch.setattr(snippet_module.deepseek, "chat_completion_json", fake_chat_completion_json)

    response = app_client.post(
        "/api/v1/agent/snippet-question",
        json=_payload(),
        headers=auth_headers(),
    )

    assert response.status_code == 504
    assert response.json()["detail"] == {
        "code": "timeout",
        "message": "DeepSeek 请求超时",
    }
