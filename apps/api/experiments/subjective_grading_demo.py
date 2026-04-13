from __future__ import annotations

import base64
import json
import os
import re
from typing import Any

STRICTNESS = ("strict", "normal", "loose")
FIXED_OPENAI_API_KEY_ENV_NAMES = ("SUBJECTIVE_GRADING_DEEPSEEK_API_KEY", "OPENAI_API_KEY")
GENERATION_OPENROUTER_API_KEY_ENV_NAMES = ("SUBJECTIVE_GRADING_OPENROUTER_API_KEY", "OPENROUTER_API_KEY")
OCR_OPENROUTER_API_KEY_ENV_NAMES = ("SUBJECTIVE_GRADING_OCR_OPENROUTER_API_KEY", *GENERATION_OPENROUTER_API_KEY_ENV_NAMES)
FIXED_OPENAI_API_KEY = next((os.getenv(name, "").strip() for name in FIXED_OPENAI_API_KEY_ENV_NAMES if os.getenv(name, "").strip()), "")
FIXED_OPENAI_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-reasoner"
GENERATION_OPENROUTER_API_KEY = next((os.getenv(name, "").strip() for name in GENERATION_OPENROUTER_API_KEY_ENV_NAMES if os.getenv(name, "").strip()), "")
GENERATION_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
GENERATION_OPENROUTER_MODEL = "google/gemini-3.1-pro-preview"
OCR_OPENROUTER_API_KEY = next((os.getenv(name, "").strip() for name in OCR_OPENROUTER_API_KEY_ENV_NAMES if os.getenv(name, "").strip()), "")
OCR_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OCR_OPENROUTER_MODEL = "google/gemini-2.5-flash"
DEFAULT_TEMP = 0.1
STATE_VERSION = 3


def require_api_key(api_key: str, env_names: tuple[str, ...], label: str) -> str:
    if api_key:
        return api_key
    raise RuntimeError(f"未检测到 {label} API Key，请设置环境变量：{', '.join(env_names)}")


def fnum(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default

def norm(text: str) -> str:
    text = str(text or "").strip().lower()
    for a, b in {"，": ",", "。": ".", "；": ";", "：": ":", "（": "(", "）": ")"}.items():
        text = text.replace(a, b)
    # 【修改点1】：直接移除所有空白字符（包括空格、换行、制表符等），防止(例如) "Pi > Pk" 和 "Pi>Pk" 匹配失败
    return re.sub(r"\s+", "", text)

def split_items(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"[\n,，;；]", str(text or "")) if x.strip()]

def join_items(items: list[str]) -> str:
    return ", ".join(x for x in items if x)

def build_point(title="", score=1.0, desc="", aliases=None, deduction="", strictness="normal") -> dict[str, Any]:
    return {
        "title": title,
        "max_score": round(max(fnum(score), 0.0), 2),
        "description": desc,
        "acceptable_aliases": list(aliases or []),
        "deduction_notes": deduction,
        "strictness": strictness if strictness in STRICTNESS else "normal",
    }

def build_subq(index: int, **kwargs: Any) -> dict[str, Any]:
    resolved_type = "result" if kwargs.get("question_type") == "result" else "reasoning"
    return {
        "index": index,
        "label": kwargs.get("label") or f"({index})",
        "prompt": kwargs.get("prompt") or "",
        "question_type": resolved_type,
        "suggested_question_type": "result" if kwargs.get("suggested_question_type") == "result" else resolved_type,
        "max_score": round(max(fnum(kwargs.get("max_score"), 0.0), 0.0), 2),
        "result_answer": kwargs.get("result_answer") or "",
        "result_aliases": list(kwargs.get("result_aliases") or []),
        "result_grading_notes": kwargs.get("result_grading_notes") or "",
        "scoring_points": list(kwargs.get("scoring_points") or []),
    }

def renumber(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for i, item in enumerate(items, start=1):
        clean_item = dict(item)
        clean_item.pop("index", None)
        out.append(build_subq(i, **clean_item))
    return out

def total_score(subqs: list[dict[str, Any]]) -> float:
    return round(sum(max(fnum(x.get("max_score")), 0.0) for x in subqs), 2)

def example_state() -> dict[str, Any]:
    return {
        "question_title": "",
        "question_stem": "",
        "reference_answer": "",
        "student_answer": "",
        "sub_questions": [],
        "ocr_text": "",
        "ocr_debug": None,
        "ocr_error": None,
        "ocr_image_name": "",
    }

def ensure_state(st: Any) -> None:
    if st.session_state.get("state_version") != STATE_VERSION:
        st.session_state.update(example_state())
        st.session_state["model_name"] = DEFAULT_MODEL
        st.session_state["temperature"] = DEFAULT_TEMP
        st.session_state["last_output"] = None
        st.session_state["last_debug"] = None
        st.session_state["state_version"] = STATE_VERSION

def add_subq(st: Any, qtype: str) -> None:
    items = list(st.session_state.get("sub_questions", []))
    items.append(build_subq(len(items) + 1, question_type=qtype))
    st.session_state["sub_questions"] = renumber(items)

def remove_subq(st: Any, idx: int) -> None:
    items = list(st.session_state.get("sub_questions", []))
    if len(items) <= 1:
        return
    if 0 <= idx < len(items):
        items.pop(idx)
        st.session_state["sub_questions"] = renumber(items)

def add_point(st: Any, sub_idx: int) -> None:
    items = list(st.session_state.get("sub_questions", []))
    subq = dict(items[sub_idx])
    points = list(subq.get("scoring_points", []))
    points.append(build_point())
    subq["scoring_points"] = points
    subq.pop("index", None)
    items[sub_idx] = build_subq(sub_idx + 1, **subq)
    st.session_state["sub_questions"] = renumber(items)

def remove_point(st: Any, sub_idx: int, point_idx: int) -> None:
    items = list(st.session_state.get("sub_questions", []))
    subq = dict(items[sub_idx])
    points = list(subq.get("scoring_points", []))
    if 0 <= point_idx < len(points):
        points.pop(point_idx)
        subq["scoring_points"] = points
        subq.pop("index", None)
        items[sub_idx] = build_subq(sub_idx + 1, **subq)
        st.session_state["sub_questions"] = renumber(items)

def validate(stem: str, subqs: list[dict[str, Any]]) -> list[str]:
    errors = []
    if not str(stem or "").strip():
        errors.append("请先填写题干。")
    if not subqs:
        errors.append("请至少配置一个小问。")
    for subq in subqs:
        if not subq["prompt"]:
            errors.append(f"{subq['label']} 缺少小问描述。")
        if subq["max_score"] <= 0:
            errors.append(f"{subq['label']} 分值必须大于 0。")
        if subq["question_type"] == "result":
            if not subq["result_answer"]:
                errors.append(f"{subq['label']} 是结果型小问，必须填写标准结果。")
        else:
            if not subq["scoring_points"]:
                errors.append(f"{subq['label']} 是说理型小问，至少需要一个采分点。")
            for i, p in enumerate(subq["scoring_points"], start=1):
                if not p["title"] or not p["description"]:
                    errors.append(f"{subq['label']} 的采分点 {i} 信息不完整。")
    return errors

def count_subq_types(subqs: list[dict[str, Any]]) -> tuple[int, int]:
    result_count = sum(1 for subq in subqs if subq["question_type"] == "result")
    reasoning_count = sum(1 for subq in subqs if subq["question_type"] == "reasoning")
    return result_count, reasoning_count

def collect_generation_warnings(subqs: list[dict[str, Any]]) -> list[str]:
    warnings: list[str] = []
    for subq in subqs:
        if not subq["label"]:
            warnings.append("存在缺少小问标号的生成项。")
        if not subq["prompt"]:
            warnings.append(f"{subq['label'] or '某个小问'} 缺少小问描述，需要补全。")
        if subq["question_type"] == "result":
            if not subq["result_answer"]:
                warnings.append(f"{subq['label']} 被识别为结果型，但缺少标准结果。")
        else:
            if not subq["scoring_points"]:
                warnings.append(f"{subq['label']} 被识别为说理型，但没有生成采分点。")
            for i, point in enumerate(subq["scoring_points"], start=1):
                if not point["title"] or not point["description"]:
                    warnings.append(f"{subq['label']} 的采分点 {i} 信息不完整，需要补全。")
    deduped: list[str] = []
    for item in warnings:
        if item not in deduped:
            deduped.append(item)
    return deduped

def precheck(subqs: list[dict[str, Any]], student_answer: str) -> list[dict[str, Any]]:
    answer = norm(student_answer)
    hints = []
    for subq in subqs:
        if subq["question_type"] == "result":
            candidates = [subq["result_answer"], *subq["result_aliases"]]
            hits = [x for x in candidates if norm(x) and norm(x) in answer]
            hints.append({"label": subq["label"], "type": "result", "matched_candidates": hits, "strict_match_hint": bool(hits)})
        else:
            points = []
            for point in subq["scoring_points"]:
                hits = [x for x in point["acceptable_aliases"] if norm(x) and norm(x) in answer]
                points.append({"title": point["title"], "matched_aliases": hits, "strictness": point["strictness"]})
            hints.append({"label": subq["label"], "type": "reasoning", "point_hints": points})
    return hints

def zero_result(subqs: list[dict[str, Any]], message: str) -> dict[str, Any]:
    return {
        "total_score": 0.0,
        "overall_feedback": message,
        "strengths": [],
        "sub_question_results": [
            {
                "label": x["label"],
                "question_type": x["question_type"],
                "awarded_score": 0.0,
                "extracted_answer": "",
                "summary": message,
                "missing_points": [p["title"] for p in x["scoring_points"]] if x["question_type"] == "reasoning" else [x["label"]],
                "result_evaluation": {"awarded_score": 0.0, "matched": False, "matched_answer": "", "reason": message, "evidence_quote": ""} if x["question_type"] == "result" else None,
                "scoring_point_results": [{"title": p["title"], "awarded_score": 0.0, "hit": False, "confidence": 1.0, "reason": message, "evidence_quote": ""} for p in x["scoring_points"]],
            }
            for x in subqs
        ],
    }

def coerce_generated_subqs(raw: dict[str, Any]) -> list[dict[str, Any]]:
    raw_items = raw.get("sub_questions") if isinstance(raw.get("sub_questions"), list) else []
    items: list[dict[str, Any]] = []
    for i, item in enumerate(raw_items, start=1):
        if not isinstance(item, dict):
            continue
        qtype = "result" if item.get("question_type") == "result" else "reasoning"
        if qtype == "result":
            items.append(
                build_subq(
                    i,
                    label=str(item.get("label") or f"({i})").strip(),
                    prompt=str(item.get("prompt") or "").strip(),
                    question_type="result",
                    suggested_question_type="result",
                    max_score=fnum(item.get("max_score"), 0.0),
                    result_answer=str(item.get("result_answer") or "").strip(),
                    result_aliases=[str(x).strip() for x in item.get("result_aliases", []) if str(x).strip()],
                    result_grading_notes=str(item.get("result_grading_notes") or "").strip(),
                )
            )
        else:
            points = []
            for point in item.get("scoring_points", []):
                if not isinstance(point, dict):
                    continue
                points.append(
                    build_point(
                        str(point.get("title") or "").strip(),
                        fnum(point.get("max_score"), 0.0),
                        str(point.get("description") or "").strip(),
                        [str(x).strip() for x in point.get("acceptable_aliases", []) if str(x).strip()],
                        str(point.get("deduction_notes") or "").strip(),
                        str(point.get("strictness") or "normal").strip(),
                    )
                )
            items.append(
                build_subq(
                    i,
                    label=str(item.get("label") or f"({i})").strip(),
                    prompt=str(item.get("prompt") or "").strip(),
                    question_type="reasoning",
                    suggested_question_type="reasoning",
                    max_score=fnum(item.get("max_score"), 0.0),
                    scoring_points=points,
                )
            )
    return renumber(items)

def coerce_output(raw: dict[str, Any], subqs: list[dict[str, Any]]) -> dict[str, Any]:
    by_label = {str(x.get("label") or "").strip(): x for x in raw.get("sub_question_results", []) if isinstance(x, dict)}
    out, total = [], 0.0
    for subq in subqs:
        src = by_label.get(subq["label"], {})
        if subq["question_type"] == "result":
            ev = src.get("result_evaluation") if isinstance(src.get("result_evaluation"), dict) else {}
            awarded = min(max(fnum(ev.get("awarded_score")), 0.0), subq["max_score"])
            result_ev = {
                "awarded_score": round(awarded, 2),
                "matched": bool(ev.get("matched")) if ev else awarded > 0,
                "matched_answer": str(ev.get("matched_answer") or "").strip(),
                "reason": str(ev.get("reason") or "模型未返回结果判定说明。").strip(),
                "evidence_quote": str(ev.get("evidence_quote") or "").strip(),
            }
            point_results = []
        else:
            point_src = {str(x.get("title") or "").strip(): x for x in src.get("scoring_point_results", []) if isinstance(x, dict)}
            point_results, awarded = [], 0.0
            for point in subq["scoring_points"]:
                psrc = point_src.get(point["title"], {})
                pscore = min(max(fnum(psrc.get("awarded_score")), 0.0), point["max_score"])
                awarded += pscore
                point_results.append(
                    {
                        "title": point["title"],
                        "awarded_score": round(pscore, 2),
                        "hit": bool(psrc.get("hit")) if psrc else pscore > 0,
                        "confidence": round(min(max(fnum(psrc.get("confidence")), 0.0), 1.0), 2),
                        "reason": str(psrc.get("reason") or "模型未返回该采分点说明。").strip(),
                        "evidence_quote": str(psrc.get("evidence_quote") or "").strip(),
                    }
                )
            awarded = round(min(awarded, subq["max_score"]), 2)
            result_ev = None
        out.append(
            {
                "label": subq["label"],
                "question_type": subq["question_type"],
                "awarded_score": awarded,
                "extracted_answer": str(src.get("extracted_answer") or "").strip(),
                "summary": str(src.get("summary") or "模型未返回该小问总结。").strip(),
                "missing_points": [str(x).strip() for x in src.get("missing_points", []) if str(x).strip()],
                "result_evaluation": result_ev,
                "scoring_point_results": point_results,
            }
        )
        total += awarded
    return {
        "total_score": round(total, 2),
        "overall_feedback": str(raw.get("overall_feedback") or "模型未返回总体评价。").strip(),
        "strengths": [str(x).strip() for x in raw.get("strengths", []) if str(x).strip()],
        "sub_question_results": out,
    }

def extract_json(text: str) -> dict[str, Any]:
    text = str(text or "").strip()
    if not text:
        raise ValueError("模型没有返回内容。")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise ValueError("模型返回内容不是合法 JSON。") from None
        return json.loads(match.group(0))

def ocr_system_prompt() -> str:
    return (
        "你是一名严谨的 408 考研手写答案转写助手。"
        "你的任务只是把图片中的手写作答忠实转写成文本，不做判分，不做总结，不做补答。"
        "只能根据图片中可见内容转写，禁止根据题意、常识或参考答案自行补全。"
        "如果局部字迹不清晰，请使用统一占位符[无法辨认]。"
        "数学符号、大小关系、箭头、上下标、括号、序号(如(1)(2)(3))要尽量保留原意。"
        "只输出一个合法 JSON 对象。"
    )

def ocr_user_prompt(title: str, stem: str) -> str:
    schema = {
        "transcribed_text": "(1) ...\n(2) ...",
        "ocr_warnings": ["第2行末尾字迹模糊"],
        "confidence_note": "整体可读，个别符号不清晰",
    }
    return (
        "请转写这张 408 主观题手写作答图片。\n"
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

def call_ocr_model(image_bytes: bytes, mime_type: str, title: str, stem: str) -> tuple[dict[str, Any], dict[str, Any]]:
    from openai import OpenAI

    api_key = require_api_key(OCR_OPENROUTER_API_KEY, OCR_OPENROUTER_API_KEY_ENV_NAMES, "OCR OpenRouter")
    data_url = f"data:{mime_type};base64,{base64.b64encode(image_bytes).decode('ascii')}"
    client = OpenAI(
        api_key=api_key,
        base_url=OCR_OPENROUTER_BASE_URL,
    )
    resp = client.chat.completions.create(
        model=OCR_OPENROUTER_MODEL,
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": ocr_system_prompt()},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": ocr_user_prompt(title, stem)},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            },
        ],
    )
    raw = ""
    if getattr(resp, "choices", None):
        raw = getattr(resp.choices[0].message, "content", "") or ""
    parsed = extract_json(raw)
    transcribed_text = str(parsed.get("transcribed_text") or "").strip()
    warnings = [str(x).strip() for x in parsed.get("ocr_warnings", []) if str(x).strip()]
    result = {
        "transcribed_text": transcribed_text,
        "ocr_warnings": warnings,
        "confidence_note": str(parsed.get("confidence_note") or "").strip(),
    }
    debug = {
        "parsed_json": parsed,
        "raw_response_text": raw,
        "request_id": getattr(resp, "_request_id", None),
        "model": OCR_OPENROUTER_MODEL,
        "base_url": OCR_OPENROUTER_BASE_URL,
    }
    return result, debug

def system_prompt() -> str:
    return (
        "你是一名严谨的 408 考研主观题阅卷专家。题目包含多个小问。"
        "请严格根据题目配置和学生作答阅卷，并遵守以下硬规则。"
        "<Rules>"
        "1. 必须先按题号(如(1)(2)(3))或语义精准切分学生作答；每个小问只与对应配置匹配，严格禁止跨小问得分。"
        "2. 对结果型小问，配置中的标准结果和等价写法是绝对判分锚点。即使你自己重新做题得到不同答案，也绝不允许改判分数。"
        "3. 如果你怀疑配置答案有误，只能在评分理由或小问总结中提示“配置答案可能有误”，但仍必须按配置答案完成判分。"
        "4. 对说理型小问，必须按采分点逐点给分；给分必须有依据，证据必须来自该小问切分出的学生原文。"
        "5. 不允许输出自相矛盾的结果；分数、matched、summary、reason 必须彼此一致。"
        "</Rules>"
        "<Output_Format>"
        "你必须且只能输出一个合法的 JSON 对象。"
        "不要输出 Markdown 标记，不要输出代码块，不要输出任何额外说明。"
        "</Output_Format>"
    )

def generation_system_prompt() -> str:
    return (
        "你是一名严谨的 408 考研主观题命题与阅卷专家。"
        "你的任务不是直接判分，而是先根据题干和参考答案，生成一份可人工复核的评分规则草稿。"
        "你必须优先按题号拆分小问。若题干中已经存在(1)(2)(3)等显式编号，必须一一对应生成，不得合并，不得漏掉。"
        "只有在题干完全没有显式编号时，才允许按语义拆分。"
        "对有明确数值、结果、序列、大小关系、能否判断、真伪判断、排序结果、遍历序列、地址/容量/复杂度最终值的小问，优先生成 result 类型。"
        "对要求解释原因、说明过程、分析退化、证明结论、比较方法优劣、给出理由或阐述条件的小问，优先生成 reasoning 类型。"
        "对混合型小问，如果题干同时要求“先给结果，再说明理由”，应优先拆成两个相邻小问草稿，避免把结果分和理由分混在一个 result 小问里。"
        "reasoning 类型的采分点必须写成可观察、可命中的阅卷点，而不是空泛复述答案。"
        "采分点要尽量围绕关键结论、必要条件、核心步骤、复杂度、边界条件、退化原因、功能说明等 408 常见给分依据。"
        "输出必须且只能是一个合法 JSON 对象。"
    )

def generation_user_prompt(title: str, stem: str, ref: str) -> str:
    schema = {
        "sub_questions": [
            {
                "label": "(1)",
                "prompt": "小问内容",
                "question_type": "result",
                "max_score": 4,
                "result_answer": "标准结果",
                "result_aliases": ["等价写法1", "等价写法2"],
                "result_grading_notes": "结果型备注",
            },
            {
                "label": "(2)",
                "prompt": "小问内容",
                "question_type": "reasoning",
                "max_score": 6,
                "scoring_points": [
                    {
                        "title": "采分点",
                        "max_score": 2,
                        "description": "采分点说明",
                        "acceptable_aliases": ["同义表达"],
                        "deduction_notes": "常见失分点",
                        "strictness": "normal",
                    }
                ],
            },
        ]
    }
    return (
        "请根据以下信息自动生成评分规则草稿：\n"
        f"题目标题：{json.dumps(title, ensure_ascii=False)}\n"
        f"题干：{json.dumps(stem, ensure_ascii=False)}\n"
        f"参考答案：{json.dumps(ref, ensure_ascii=False)}\n"
        "生成要求："
        "1. 优先按题号拆分小问；题干若有(1)(2)(3)，必须逐一对应生成，不能漏题、并题、乱序。"
        "2. 对‘求值、计算、写出结果、给出序列、判断能否、比较大小、写出地址/容量/复杂度最终值’这类小问，优先设为 result。"
        "3. 对‘说明原因、简述过程、分析为什么、证明、论证、比较优劣、说明条件’这类小问，优先设为 reasoning。"
        "4. 如果某个小问同时包含“结果 + 理由”两个评分目标，优先拆成两个小问草稿：前一个 result，后一个 reasoning，并保持顺序相邻。"
        "5. result 的 result_answer 要尽量给出规范答案；result_aliases 应补充常见等价写法、单位写法、顺序写法、数学符号写法。"
        "6. reasoning 的采分点要简洁、可观察、可直接用于判分，避免写成大段标准答案。"
        "7. 采分点标题要短，description 写清命中标准，acceptable_aliases 补充常见同义说法，deduction_notes 写典型失分点。"
        "8. max_score 结合参考答案信息做合理估计；如果参考答案明显分成若干同等重要部分，可做相对均衡分配。"
        "9. 只返回合法 JSON。\n"
        f"JSON 结构参考：{json.dumps(schema, ensure_ascii=False)}"
    )

def user_prompt(title: str, stem: str, ref: str, subqs: list[dict[str, Any]], student: str) -> str:
    schema = {
        "total_score": total_score(subqs),
        "overall_feedback": "整题总评",
        "strengths": ["整题亮点"],
        "sub_question_results": [
            {
                "label": q["label"],
                "question_type": q["question_type"],
                "awarded_score": q["max_score"],
                "extracted_answer": "学生在该小问的作答切片",
                "summary": "该小问总结",
                "missing_points": ["缺失点"],
                "result_evaluation": {
                    "awarded_score": q["max_score"],
                    "matched": True,
                    "matched_answer": "命中的结果",
                    "reason": "为什么给这个分",
                    "evidence_quote": "学生原文证据",
                } if q["question_type"] == "result" else None,
                "scoring_point_results": [
                    {
                        "title": p["title"],
                        "awarded_score": p["max_score"],
                        "hit": True,
                        "confidence": 0.9,
                        "reason": "得分理由",
                        "evidence_quote": "学生原文证据",
                    } for p in q["scoring_points"]
                ] if q["question_type"] == "reasoning" else [],
            } for q in subqs
        ],
    }
    return (
        "请先切分学生完整作答，再逐小问评分，并严格遵守系统规则。\n"
        f"题目标题：{json.dumps(title, ensure_ascii=False)}\n"
        f"题干：{json.dumps(stem, ensure_ascii=False)}\n"
        f"参考答案：{json.dumps(ref, ensure_ascii=False)}\n"
        f"小问配置：{json.dumps(subqs, ensure_ascii=False)}\n"
        f"预检查提示：{json.dumps(precheck(subqs, student), ensure_ascii=False)}\n"
        f"学生完整作答：{json.dumps(student, ensure_ascii=False)}\n"
        "请按以下输出规约返回："
        "1. sub_question_results 必须覆盖所有小问，label 必须与小问配置完全一致。"
        "2. 每个小问必须先给出 extracted_answer，再基于 extracted_answer 判分。"
        # 【修改点2】：弱化 precheck 提示的绝对性，让模型依靠自身理解对比结果语义。
        "3. 对结果型小问，预检查提示(precheck_hints)仅基于字符串包含匹配，可能存在排版/空格差异导致的误判。你必须自己比对学生原文的语义/数学表达是否等价于 result_answer 或 aliases，只要逻辑表达等同即可判定为命中并给分。但依旧禁止私自更改或推翻配置里正确的参考答案。"
        "4. 如果结果型小问未命中配置结果，result_evaluation.matched 应为 false，awarded_score 应与“不匹配”结论保持一致，不能自相矛盾。"
        "5. 如果 result_evaluation.reason 或 summary 明确写了“不匹配”“应给0分”“未命中”，就不要再给高分。"
        "6. 说理型小问必须按 scoring_point_results 逐点给分，不得跨小问引用证据。"
        "7. evidence_quote 只能引用对应小问的学生原文；没有明确证据时返回空字符串。"
        "8. total_score 必须等于各小问 awarded_score 之和。"
        "9. 只能返回一个合法 JSON 对象。\n"
        f"JSON 结构参考：{json.dumps(schema, ensure_ascii=False)}"
    )

def review_system_prompt() -> str:
    return (
        "你是一名 408 主观题判分结果复核员。"
        "你的任务不是重新判题，而是检查一份已有判分 JSON 是否自洽，并在必要时做最小修正。"
        "只允许修正结构矛盾、分数矛盾、matched 与 reason/summary 冲突、total_score 求和错误。"
        "禁止根据你自己的重新解题去改变原始判分结论。"
        "你必须且只能输出一个合法 JSON 对象。"
    )

def review_user_prompt(title: str, stem: str, ref: str, subqs: list[dict[str, Any]], student: str, grading_json: dict[str, Any]) -> str:
    return (
        "请复核下面这份判分结果，只做一致性检查与最小修正：\n"
        f"题目标题：{json.dumps(title, ensure_ascii=False)}\n"
        f"题干：{json.dumps(stem, ensure_ascii=False)}\n"
        f"参考答案：{json.dumps(ref, ensure_ascii=False)}\n"
        f"小问配置：{json.dumps(subqs, ensure_ascii=False)}\n"
        f"学生完整作答：{json.dumps(student, ensure_ascii=False)}\n"
        f"待复核判分 JSON：{json.dumps(grading_json, ensure_ascii=False)}\n"
        "复核要求："
        "1. 不要重判题，只检查结果是否自洽。"
        "2. 如果 matched=false，却 awarded_score>0，或 reason/summary 明确写“不匹配/未命中/应给0分”却仍高分，应做最小修正。"
        "3. total_score 必须等于各小问 awarded_score 之和。"
        "4. 不要新增 schema 之外字段。"
        "5. 只返回修正后的合法 JSON。"
    )

def generate_scoring_rules(temp: float, title: str, stem: str, ref: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from openai import OpenAI

    api_key = require_api_key(GENERATION_OPENROUTER_API_KEY, GENERATION_OPENROUTER_API_KEY_ENV_NAMES, "generation OpenRouter")
    client = OpenAI(
        api_key=api_key,
        base_url=GENERATION_OPENROUTER_BASE_URL,
    )
    resp = client.chat.completions.create(
        model=GENERATION_OPENROUTER_MODEL,
        temperature=temp,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": generation_system_prompt()},
            {"role": "user", "content": generation_user_prompt(title, stem, ref)},
        ],
    )
    raw = ""
    if getattr(resp, "choices", None):
        raw = getattr(resp.choices[0].message, "content", "") or ""
    parsed = extract_json(raw)
    generated_subqs = coerce_generated_subqs(parsed)
    result_count, reasoning_count = count_subq_types(generated_subqs)
    warnings = collect_generation_warnings(generated_subqs)
    valid_count = sum(1 for subq in generated_subqs if subq.get("prompt"))
    return generated_subqs, {
        "parsed_json": parsed,
        "raw_response_text": raw,
        "request_id": getattr(resp, "_request_id", None),
        "model": GENERATION_OPENROUTER_MODEL,
        "base_url": GENERATION_OPENROUTER_BASE_URL,
        "warnings": warnings,
        "summary": {
            "sub_question_count": len(generated_subqs),
            "result_count": result_count,
            "reasoning_count": reasoning_count,
            "valid_count": valid_count,
        },
    }

def review_grading_output(api_key: str, base_url: str | None, model: str, title: str, stem: str, ref: str, student: str, subqs: list[dict[str, Any]], grading_json: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    from openai import OpenAI

    client = OpenAI(api_key=api_key, **({"base_url": base_url} if base_url else {}))
    resp = client.chat.completions.create(
        model=model,
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": review_system_prompt()},
            {"role": "user", "content": review_user_prompt(title, stem, ref, subqs, student, grading_json)},
        ],
    )
    raw = ""
    if getattr(resp, "choices", None):
        raw = getattr(resp.choices[0].message, "content", "") or ""
    parsed = extract_json(raw)
    return parsed, {
        "parsed_json": parsed,
        "raw_response_text": raw,
        "request_id": getattr(resp, "_request_id", None),
    }

def call_model(api_key: str, base_url: str | None, model: str, temp: float, title: str, stem: str, ref: str, student: str, subqs: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    from openai import OpenAI

    client = OpenAI(api_key=api_key, **({"base_url": base_url} if base_url else {}))
    resp = client.chat.completions.create(
        model=model,
        temperature=temp,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": system_prompt()}, {"role": "user", "content": user_prompt(title, stem, ref, subqs, student)}],
    )
    raw = ""
    if getattr(resp, "choices", None):
        raw = getattr(resp.choices[0].message, "content", "") or ""
    parsed = extract_json(raw)
    review_debug = None
    try:
        reviewed, review_debug = review_grading_output(api_key, base_url, model, title, stem, ref, student, subqs, parsed)
    except Exception:
        reviewed = parsed
    return coerce_output(reviewed, subqs), {
        "parsed_json": reviewed,
        "raw_response_text": raw,
        "precheck_hints": precheck(subqs, student),
        "request_id": getattr(resp, "_request_id", None),
        "review_debug": review_debug,
    }

def render_results(st: Any, subqs: list[dict[str, Any]], output: dict[str, Any], debug: dict[str, Any]) -> None:
    st.subheader("判分报告")
    st.metric("整题总分", f"{output['total_score']:.2f} / {total_score(subqs):.2f}")
    st.write(output["overall_feedback"])
    if output["strengths"]:
        for item in output["strengths"]:
            st.write(f"- {item}")
    by_label = {x["label"]: x for x in output["sub_question_results"]}
    for subq in subqs:
        item = by_label.get(subq["label"])
        if not item:
            continue
        with st.container(border=True):
            cols = st.columns([2.2, 1.3, 1.1])
            cols[0].markdown(f"**{subq['label']} {'结果型' if subq['question_type']=='result' else '说理型'}**")
            cols[1].markdown(f"`{item['awarded_score']:.2f}/{subq['max_score']:.2f}`")
            cols[2].markdown("✔️" if item["awarded_score"] > 0 else "✖️")
            st.write(item["summary"])
            if item["extracted_answer"]:
                st.caption(f"切分作答：{item['extracted_answer']}")
            if subq["question_type"] == "result" and item["result_evaluation"]:
                ev = item["result_evaluation"]
                st.caption(ev["reason"])
                if ev["matched_answer"]:
                    st.caption(f"命中结果：{ev['matched_answer']}")
            else:
                for point in item["scoring_point_results"]:
                    st.write(f"- {point['title']}：{point['awarded_score']:.2f} 分")
                    st.caption(point["reason"])
            if item["missing_points"]:
                st.write("缺失点：")
                for miss in item["missing_points"]:
                    st.write(f"- {miss}")
    with st.expander("结构化 JSON 原始结果"):
        st.json(debug["parsed_json"], expanded=True)
    with st.expander("预检查提示"):
        st.json(debug["precheck_hints"], expanded=False)
    if debug.get("review_debug"):
        with st.expander("一致性复核 JSON"):
            st.json(debug["review_debug"]["parsed_json"], expanded=True)

def render_generation_debug(st: Any, debug: dict[str, Any]) -> None:
    summary = debug.get("summary") or {}
    if debug.get("model"):
        st.caption(f"生成模型：{debug['model']} @ {debug.get('base_url') or 'default'}")
    if summary:
        st.info(
            "识别出 "
            f"{int(summary.get('sub_question_count', 0))} 个小题，"
            f"其中 result {int(summary.get('result_count', 0))} 个，"
            f"reasoning {int(summary.get('reasoning_count', 0))} 个。"
        )
    if debug.get("warnings"):
        for item in debug["warnings"]:
            st.warning(item)
    with st.expander("自动生成评分规则草稿 - 原始 JSON"):
        st.json(debug["parsed_json"], expanded=True)
        if debug.get("request_id"):
            st.caption(f"request_id: {debug['request_id']}")

def render_ocr_debug(st: Any, debug: dict[str, Any]) -> None:
    if debug.get("model"):
        st.caption(f"OCR 模型：{debug['model']} @ {debug.get('base_url') or 'default'}")
    with st.expander("OCR 调试信息"):
        st.json(debug.get("parsed_json") or {}, expanded=True)
        if debug.get("request_id"):
            st.caption(f"request_id: {debug['request_id']}")

def main() -> None:
    import streamlit as st

    st.set_page_config(page_title="408 主观题判分 Demo", page_icon="🧠", layout="wide")
    ensure_state(st)
    st.session_state.setdefault("last_generation_debug", None)
    st.title("408 主观题大模型判分 Demo")
    st.caption("先自动生成评分规则草稿，再人工微调并正式判分。")

    with st.sidebar:
        st.header("模型设置")
        if st.button("清空当前内容", use_container_width=True):
            st.session_state.update(example_state())
            st.session_state["last_output"] = None
            st.session_state["last_debug"] = None
            st.session_state["last_generation_debug"] = None
            st.rerun()
        api_key = FIXED_OPENAI_API_KEY
        base_url = FIXED_OPENAI_BASE_URL
        st.session_state["model_name"] = DEFAULT_MODEL
        st.text_input("OPENAI_API_KEY", value=api_key, type="password", disabled=True)
        st.text_input("OPENAI_BASE_URL", value=base_url, disabled=True)
        st.text_input("模型名", value=st.session_state["model_name"], disabled=True)
        st.caption("正式判分与一致性复核固定使用 DeepSeek。")
        st.caption("密钥从环境变量读取，不再在仓库中保存。")
        st.caption(f"DeepSeek：{' / '.join(FIXED_OPENAI_API_KEY_ENV_NAMES)}")
        st.caption(f"规则生成：{' / '.join(GENERATION_OPENROUTER_API_KEY_ENV_NAMES)}")
        st.caption(f"OCR：{' / '.join(OCR_OPENROUTER_API_KEY_ENV_NAMES)}")
        st.caption(f"评分规则草稿自动生成固定使用 OpenRouter：{GENERATION_OPENROUTER_MODEL}")
        st.caption(f"手写作答 OCR 固定使用 OpenRouter：{OCR_OPENROUTER_MODEL}")
        st.session_state["temperature"] = st.slider("temperature", 0.0, 1.0, float(st.session_state.get("temperature", DEFAULT_TEMP)), 0.05)
        st.code("streamlit run subjective_grading_demo.py", language="bash")

    c1, c2, c3 = st.columns([1.1, 1.45, 1.1], gap="large")

    with c1:
        st.subheader("题目基础信息")
        st.session_state["question_title"] = st.text_input("题目标题", value=st.session_state.get("question_title", ""))
        with st.expander("题干内容", expanded=True):
            st.session_state["question_stem"] = st.text_area("题干", value=st.session_state.get("question_stem", ""), height=260)
        with st.expander("官方参考答案", expanded=False):
            st.session_state["reference_answer"] = st.text_area("参考答案", value=st.session_state.get("reference_answer", ""), height=220)
        gen_cols = st.columns([1.8, 1])
        if gen_cols[0].button("第一步：自动生成评分规则草稿", use_container_width=True):
            stem = str(st.session_state.get("question_stem") or "").strip()
            ref = str(st.session_state.get("reference_answer") or "").strip()
            if not stem:
                st.error("请先填写题干，再生成评分规则。")
            elif not ref:
                st.error("请先填写参考答案，再生成评分规则。")
            else:
                with st.spinner("正在自动拆分小问并生成评分规则草稿..."):
                    try:
                        generated_subqs, gen_debug = generate_scoring_rules(
                            float(st.session_state["temperature"]),
                            str(st.session_state.get("question_title") or "").strip(),
                            stem,
                            ref,
                        )
                    except Exception as exc:
                        st.exception(exc)
                    else:
                        if not generated_subqs or int((gen_debug.get("summary") or {}).get("valid_count", 0)) <= 0:
                            st.error("模型没有生成有效的小问规则，请重试或手动配置。")
                        else:
                            st.session_state["sub_questions"] = generated_subqs
                            st.session_state["last_generation_debug"] = gen_debug
                            st.session_state["last_output"] = None
                            st.session_state["last_debug"] = None
                            st.rerun()
        gen_cols[1].caption("生成后建议人工复核")
        if st.session_state.get("last_generation_debug"):
            render_generation_debug(st, st.session_state["last_generation_debug"])

    with c2:
        st.subheader("小题与评分规则配置")
        subqs = list(st.session_state.get("sub_questions", []))
        updated = []
        if not subqs:
            st.info("当前还没有小问。可以先点击下方按钮新增，或先用左侧“自动生成评分规则草稿”让模型拆题。")
        for si, subq in enumerate(subqs):
            suggested_type = "result" if subq.get("suggested_question_type") == "result" else "reasoning"
            current_type_label = "结果型" if subq["question_type"] == "result" else "说理型"
            suggested_type_label = "结果型" if suggested_type == "result" else "说理型"
            row = st.columns([6, 1.2])
            with row[0]:
                with st.expander(f"{subq['label']} {current_type_label}", expanded=si == 0):
                    if subq["question_type"] == suggested_type:
                        st.caption(f"模型建议类型：{suggested_type_label}")
                    else:
                        st.caption(f"模型建议类型：{suggested_type_label}；当前已手动改为：{current_type_label}")
                    head = st.columns([1.1, 2.5, 1])
                    label = head[0].text_input(f"小问标号 {si+1}", value=subq["label"], key=f"label_{si}")
                    qtype = head[1].selectbox(f"考核类型 {si+1}", ("result", "reasoning"), index=0 if subq["question_type"] == "result" else 1, format_func=lambda x: "结果计算 / 填空型" if x == "result" else "分析说明 / 说理型", key=f"type_{si}")
                    score = head[2].number_input(f"分值 {si+1}", min_value=0.0, value=float(subq["max_score"]), step=1.0, key=f"score_{si}")
                    prompt = st.text_area(f"小问内容 {si+1}", value=subq["prompt"], height=90, key=f"prompt_{si}")
                    if qtype == "result":
                        st.caption("当前是结果型小问，请补全标准结果和等价写法。")
                        ans = st.text_input(f"标准结果 {si+1}", value=subq["result_answer"], key=f"ans_{si}")
                        aliases = st.text_input(f"等价结果 {si+1}", value=join_items(subq["result_aliases"]), key=f"aliases_{si}")
                        notes = st.text_area(f"判分备注 {si+1}", value=subq["result_grading_notes"], height=70, key=f"notes_{si}")
                        points = []
                    else:
                        st.caption("当前是说理型小问，请至少补全一个采分点。")
                        ans, aliases, notes = "", "", ""
                        raw_points = list(subq["scoring_points"]) or [build_point()]
                        points = []
                        for pi, point in enumerate(raw_points):
                            with st.container(border=True):
                                pc = st.columns([2.3, 1, 1.1])
                                ptitle = pc[0].text_input(f"采分点名称 {si+1}-{pi+1}", value=point["title"], key=f"pt_{si}_{pi}")
                                pscore = pc[1].number_input(f"分值 {si+1}-{pi+1}", min_value=0.0, value=float(point["max_score"]), step=0.5, key=f"ps_{si}_{pi}")
                                pstrict = pc[2].selectbox(f"严格度 {si+1}-{pi+1}", STRICTNESS, index=STRICTNESS.index(point["strictness"]), key=f"pr_{si}_{pi}")
                                pdesc = st.text_area(f"采分说明 {si+1}-{pi+1}", value=point["description"], height=70, key=f"pd_{si}_{pi}")
                                palias = st.text_input(f"同义表述 {si+1}-{pi+1}", value=join_items(point["acceptable_aliases"]), key=f"pa_{si}_{pi}")
                                pded = st.text_area(f"常见失分点 {si+1}-{pi+1}", value=point["deduction_notes"], height=60, key=f"pm_{si}_{pi}")
                                if st.button(f"删除采分点 {si+1}-{pi+1}", key=f"delp_{si}_{pi}"):
                                    remove_point(st, si, pi)
                                    st.rerun()
                                points.append(build_point(ptitle, pscore, pdesc, split_items(palias), pded, pstrict))
                        if st.button(f"为 {label} 新增采分点", key=f"addp_{si}", use_container_width=True):
                            add_point(st, si)
                            st.rerun()
                    updated.append(
                        build_subq(
                            si + 1,
                            label=label,
                            prompt=prompt,
                            question_type=qtype,
                            suggested_question_type=suggested_type,
                            max_score=score,
                            result_answer=ans,
                            result_aliases=split_items(aliases),
                            result_grading_notes=notes,
                            scoring_points=points,
                        )
                    )
            with row[1]:
                can_delete = len(subqs) > 1
                if st.button("删除小问", key=f"dels_{si}", use_container_width=True, disabled=not can_delete):
                    remove_subq(st, si)
                    st.rerun()
        st.session_state["sub_questions"] = renumber(updated)
        addc = st.columns(2)
        if addc[0].button("新增结果型小问", use_container_width=True):
            add_subq(st, "result")
            st.rerun()
        if addc[1].button("新增说理型小问", use_container_width=True):
            add_subq(st, "reasoning")
            st.rerun()

    with c3:
        st.subheader("用户作答与判分")
        uploaded_image = st.file_uploader(
            "上传手写作答图片",
            type=["png", "jpg", "jpeg", "webp"],
            accept_multiple_files=False,
            help="当前版本支持单张图片，先做全文转写，再沿用原判分流程。",
        )
        if uploaded_image is not None:
            st.session_state["ocr_image_name"] = uploaded_image.name
            st.image(uploaded_image, caption=uploaded_image.name, use_container_width=True)
            if st.button("识别并回填作答", use_container_width=True):
                image_bytes = uploaded_image.getvalue()
                mime_type = uploaded_image.type or "image/png"
                with st.spinner("正在识别手写作答..."):
                    try:
                        ocr_result, ocr_debug = call_ocr_model(
                            image_bytes,
                            mime_type,
                            str(st.session_state.get("question_title") or "").strip(),
                            str(st.session_state.get("question_stem") or "").strip(),
                        )
                    except Exception as exc:
                        st.session_state["ocr_error"] = str(exc)
                        st.exception(exc)
                    else:
                        transcribed_text = str(ocr_result.get("transcribed_text") or "").strip()
                        if not transcribed_text:
                            st.session_state["ocr_error"] = "OCR 未返回有效文本，未覆盖当前作答。"
                            st.error(st.session_state["ocr_error"])
                        else:
                            st.session_state["ocr_text"] = transcribed_text
                            st.session_state["ocr_debug"] = ocr_debug
                            st.session_state["ocr_error"] = None
                            st.session_state["student_answer"] = transcribed_text
                            st.success("已将 OCR 识别结果回填到学生作答区，可继续人工修改。")
                            st.rerun()
        elif st.session_state.get("ocr_image_name"):
            st.caption(f"最近一次 OCR 图片：{st.session_state['ocr_image_name']}")
        if st.session_state.get("ocr_error"):
            st.warning(st.session_state["ocr_error"])
        if st.session_state.get("ocr_debug"):
            render_ocr_debug(st, st.session_state["ocr_debug"])
        st.session_state["student_answer"] = st.text_area("学生完整作答", value=st.session_state.get("student_answer", ""), height=320, placeholder="可直接粘贴整道大题作答，模型会先按(1)(2)(3)切分。")
        if "[无法辨认]" in str(st.session_state.get("student_answer") or ""):
            st.warning("当前作答中包含 [无法辨认] 占位，系统仍会继续判分，但结果可能受识别质量影响。")
        subqs = renumber(list(st.session_state.get("sub_questions", [])))
        st.info(f"当前小问总分：{total_score(subqs):.2f}")
        errors = validate(st.session_state.get("question_stem", ""), subqs)
        if errors:
            st.error("请先补全以下空小题 / 空规则后再正式判分：")
            for err in errors:
                st.write(f"- {err}")
        if st.button("开始判分", type="primary", use_container_width=True) and not errors:
            student = str(st.session_state.get("student_answer") or "").strip()
            if not student:
                out = zero_result(subqs, "学生答案为空，按 0 分处理。")
                st.session_state["last_output"] = out
                st.session_state["last_debug"] = {"parsed_json": out, "precheck_hints": precheck(subqs, student), "raw_response_text": "", "request_id": None}
                st.rerun()
            if not api_key:
                st.error(f"未检测到 OPENAI_API_KEY，请先设置环境变量：{', '.join(FIXED_OPENAI_API_KEY_ENV_NAMES)}。")
            else:
                with st.spinner("正在按小问切分并判分..."):
                    try:
                        out, debug = call_model(api_key, base_url or None, st.session_state["model_name"], float(st.session_state["temperature"]), st.session_state["question_title"], st.session_state["question_stem"], st.session_state["reference_answer"], student, subqs)
                    except Exception as exc:
                        st.exception(exc)
                    else:
                        st.session_state["last_output"] = out
                        st.session_state["last_debug"] = debug
                        st.rerun()
        if st.session_state.get("last_output") and st.session_state.get("last_debug"):
            render_results(st, subqs, st.session_state["last_output"], st.session_state["last_debug"])

if __name__ == "__main__":
    main()
