from __future__ import annotations

import base64
import json
import re
from typing import Any

from zhentiqiang_llm import API_SUBJECTIVE_OCR_TASK, LLMError, OpenAICompatibleClient

from app.core.config import llm_task_config
from app.services.service_errors import UpstreamServiceError


def extract_json_object(text: str) -> dict[str, Any]:
    payload = str(text or "").strip()
    if not payload:
        raise ValueError("模型没有返回内容。")
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", payload, flags=re.S)
        if not match:
            raise ValueError("模型返回内容不是合法 JSON。") from None
        return json.loads(match.group(0))


def ocr_system_prompt(exam_context: dict[str, str]) -> str:
    return (
        "你是一名严谨的考研手写答案转写助手。"
        f"当前考试语境：{exam_context['examContextLabel']}（examCode={exam_context['examCode']}）。"
        "你的任务只是把图片中的手写作答忠实转写成文本，不做判分，不做总结，不做补答。"
        "只能根据图片中可见内容转写，禁止根据题意、常识或参考答案自行补全。"
        "如果局部字迹不清晰，请使用统一占位符[无法辨认]。"
        "数学符号、大小关系、箭头、上下标、括号、序号(如(1)(2)(3))要尽量保留原意。"
        "只输出一个合法 JSON 对象。"
    )


def ocr_user_prompt(title: str, stem: str, exam_context: dict[str, str]) -> str:
    schema = {
        "transcribed_text": "(1) ...\n(2) ...",
        "ocr_warnings": ["第2行末尾字迹模糊"],
        "confidence_note": "整体可读，个别符号不清晰",
    }
    return (
        "请转写这张考研主观题手写作答图片。\n"
        f"考试语境：{json.dumps(exam_context, ensure_ascii=False)}\n"
        f"题目标题（仅供辨认上下文，不可据此补写答案）：{json.dumps(title, ensure_ascii=False)}\n"
        f"题干上下文（仅供辨认上下文，不可据此补写答案）：{json.dumps(stem, ensure_ascii=False)}\n"
        "转写要求："
        "1. 只忠实转写图片中可见的学生作答全文。"
        "2. 不纠错，不润色，不补全，不根据题意自行求解。"
        "3. 若能识别出(1)(2)(3)等题号，请原样保留。"
        "4. 若内容不清晰，使用[无法辨认]；若同一处存在多种可能读法，选择最接近原图的版本，并在 ocr_warnings 中说明。"
        "5. 只返回合法 JSON。\n"
        f"JSON 结构参考：{json.dumps(schema, ensure_ascii=False)}"
    )


def call_subjective_ocr_model(
    *,
    image_bytes: bytes,
    mime_type: str,
    title: str,
    stem: str,
    exam_context: dict[str, str],
) -> dict[str, Any]:
    data_url = f"data:{mime_type};base64,{base64.b64encode(image_bytes).decode('ascii')}"
    config = llm_task_config(API_SUBJECTIVE_OCR_TASK)
    try:
        parsed = OpenAICompatibleClient(config).request_json_completion_sync(
            messages=[
                {"role": "system", "content": ocr_system_prompt(exam_context)},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": ocr_user_prompt(title, stem, exam_context)},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                },
            ],
            temperature=0.0,
            response_format={"type": "json_object"},
        )
    except LLMError as exc:
        raise UpstreamServiceError(exc.message) from exc
    return {
        "recognizedText": str(parsed.get("transcribed_text") or "").strip(),
        "warnings": [str(item).strip() for item in (parsed.get("ocr_warnings") or []) if str(item).strip()],
        "confidenceNote": str(parsed.get("confidence_note") or "").strip(),
    }
