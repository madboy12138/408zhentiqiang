from __future__ import annotations

import base64
import json
import re
from typing import Any

import httpx

from app.core.config import settings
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
    if not settings.subjective_ocr_api_key:
        raise UpstreamServiceError("后端未配置手写作答 OCR 服务，请先设置 SUBJECTIVE_OCR_API_KEY。")

    data_url = f"data:{mime_type};base64,{base64.b64encode(image_bytes).decode('ascii')}"
    payload = {
        "model": settings.subjective_ocr_model,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": ocr_system_prompt(exam_context)},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": ocr_user_prompt(title, stem, exam_context)},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            },
        ],
    }
    headers = {
        "Authorization": f"Bearer {settings.subjective_ocr_api_key}",
        "Content-Type": "application/json",
    }
    try:
        # OCR 图片请求体较大，当前本地代理链路会偶发直接断开连接；
        # 这里固定直连上游，避免把代理层的重置误判成 OCR 服务不可用。
        with httpx.Client(timeout=settings.subjective_ocr_timeout_seconds, trust_env=False) as client:
            response = client.post(
                f"{settings.subjective_ocr_base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=payload,
            )
    except httpx.HTTPError as exc:
        raise UpstreamServiceError("手写作答 OCR 服务连接失败，请稍后重试。") from exc

    try:
        response_payload = response.json() if response.content else {}
    except ValueError:
        response_payload = {}
    if response.status_code >= 400:
        detail = response_payload.get("error", {}).get("message") or response_payload.get("detail") or "主观题 OCR 识别失败"
        raise UpstreamServiceError(str(detail))

    raw_text = ""
    choices = response_payload.get("choices") if isinstance(response_payload, dict) else None
    if isinstance(choices, list) and choices:
        raw_text = str(((choices[0] or {}).get("message") or {}).get("content") or "")

    try:
        parsed = extract_json_object(raw_text)
    except ValueError as exc:
        raise UpstreamServiceError(f"手写作答 OCR 返回格式无效：{exc}") from exc
    return {
        "recognizedText": str(parsed.get("transcribed_text") or "").strip(),
        "warnings": [str(item).strip() for item in (parsed.get("ocr_warnings") or []) if str(item).strip()],
        "confidenceNote": str(parsed.get("confidence_note") or "").strip(),
        "rawResponseText": raw_text,
    }
