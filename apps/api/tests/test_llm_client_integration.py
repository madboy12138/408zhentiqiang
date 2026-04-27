from __future__ import annotations

from zhentiqiang_llm import API_SUBJECTIVE_GRADING_TASK, API_SUBJECTIVE_OCR_TASK

from app.services import subjective_grading_service, subjective_ocr_service
from tests.support import build_question


def test_subjective_ocr_uses_api_ocr_task_and_direct_connection(monkeypatch) -> None:
    captured: dict = {}

    class FakeClient:
        def __init__(self, config) -> None:
            captured["config"] = config

        def request_json_completion_sync(self, **kwargs):
            captured["kwargs"] = kwargs
            return {
                "transcribed_text": "学生作答",
                "ocr_warnings": ["第1行模糊"],
                "confidence_note": "基本可读",
            }

    monkeypatch.setattr(subjective_ocr_service, "OpenAICompatibleClient", FakeClient)

    result = subjective_ocr_service.call_subjective_ocr_model(
        image_bytes=b"image",
        mime_type="image/png",
        title="题目",
        stem="题干",
        exam_context={"examContextLabel": "408 / 数据结构 / 综合题", "examCode": "408"},
    )

    assert captured["config"].task == API_SUBJECTIVE_OCR_TASK
    assert captured["config"].trust_env is False
    assert captured["kwargs"]["response_format"] == {"type": "json_object"}
    assert result["recognizedText"] == "学生作答"


def test_subjective_grading_uses_api_grading_task_without_json_response_format(monkeypatch) -> None:
    captured: dict = {}

    class FakeClient:
        def __init__(self, config) -> None:
            captured["config"] = config

        def request_json_completion_sync(self, **kwargs):
            captured["kwargs"] = kwargs
            return {"summary": "ok", "subQuestionResults": []}

    monkeypatch.setattr(subjective_grading_service, "OpenAICompatibleClient", FakeClient)
    question = build_question(
        question_uid="q_llm_client_grading",
        exam_code="408",
        year=2026,
        question_id=41,
        type="subjective",
        subject="os",
        title="主观题",
        stem="说明进程切换。",
        analysis="",
        point_ids=[],
        options=[],
        answer="",
        sub_questions=[{"id": 1, "stem": "说明"}],
    )

    result = subjective_grading_service.call_subjective_grading_model(
        question=question,
        grading_rubric={"totalScore": 10, "subQuestions": []},
        answer_text="学生答案",
    )

    assert captured["config"].task == API_SUBJECTIVE_GRADING_TASK
    assert captured["kwargs"]["use_json_response_format"] is False
    assert result["parsed"]["summary"] == "ok"
