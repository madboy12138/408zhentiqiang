from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.core.config import settings
from app.core.rubric_contract import ESSAY_RUBRIC_TEMPLATE_KEY
from app.db.session import SessionLocal
from app.services.authoring.rubric_schema import parse_grading_rubric, parse_sub_questions
from app.services.scoring_metadata_service import (
    derive_question_type_semantics_from_config,
    resolve_question_type_semantics,
)

def is_essay_question_type(exam_context: dict[str, str]) -> bool:
    return str(exam_context.get("rubricTemplateKey") or "").strip() == ESSAY_RUBRIC_TEMPLATE_KEY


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


def build_reference_context(answer: str, analysis: str) -> dict[str, Any]:
    return {
        "referenceAnswer": str(answer or "").strip(),
        "analysis": str(analysis or "").strip(),
    }


def build_exam_rubric_context(*, exam_code: str, section: str, question_type: str) -> dict[str, str]:
    try:
        with SessionLocal() as db:
            semantics = resolve_question_type_semantics(
                db,
                exam_code=exam_code,
                section_code=section,
                answer_type="structured_text",
                question_type_code=question_type,
            )
    except Exception:
        semantics = derive_question_type_semantics_from_config(
            exam_code=exam_code,
            section_code=section,
            answer_type="structured_text",
            question_type_code=question_type,
        )
    return {
        "examCode": semantics["examCode"],
        "examName": semantics["examName"],
        "sectionCode": semantics["sectionCode"],
        "sectionLabel": semantics["sectionLabel"],
        "questionTypeCode": semantics["questionTypeCode"],
        "questionTypeLabel": semantics["questionTypeLabel"],
        "examContextLabel": f"{semantics['examName']} / {semantics['sectionLabel']} / {semantics['questionTypeLabel']}",
        "scorerKey": semantics["scorerKey"],
        "rubricTemplateKey": semantics["rubricTemplateKey"],
        "rubricVersion": semantics["rubricVersion"],
        "resultViewKey": semantics["resultViewKey"],
    }


def generation_system_prompt(exam_context: dict[str, str]) -> str:
    if is_essay_question_type(exam_context):
        return (
            "你是一名严谨的考研写作题阅卷规则设计专家。"
            f"当前考试语境：{exam_context['examContextLabel']}（examCode={exam_context['examCode']}）。"
            "你的任务不是直接判分，而是根据完整写作题题干与参考信息，起草一份供管理员审核的写作评分依据草稿。"
            "写作题本轮必须固定输出四个评分维度：审题立意、结构组织、论证内容、语言表达。"
            "四个维度都必须使用 reasoning 类型，不得输出 result 类型。"
            "每个维度都必须包含 prompt 与 scoringPoints，scoringPoints 必须是可观察、可命中的采分点。"
            "请同时输出 extension.dimensions、extension.styleNotes、extension.outline.expectedSections。"
            "sourceQuestionLabels/sourceQuestionIndexes 固定指向单个展示小问 (1)。"
            "所有 AI 生成内容都只是草稿，status 必须为 draft。"
            "输出必须且只能是一个合法 JSON 对象。"
        )
    return (
        "你是一名严谨的考研主观题阅卷规则设计专家。"
        f"当前考试语境：{exam_context['examContextLabel']}（examCode={exam_context['examCode']}）。"
        "你的任务不是直接判分，而是根据完整题干与参考信息，自动识别整道大题中的全部展示小问，"
        "并起草一份供管理员审核的评分依据草稿。"
        "你必须先从题干中识别出完整的小问列表，再生成评分规则。"
        "如果题干中存在 (1)(2)(3)、1）2）3）、①②③ 等显式编号，必须优先按编号拆分，不能合并、漏掉或改序。"
        "如果题干没有显式编号，则按语义拆分为合理的小问。"
        "对结果明确、可严格核对最终答案的小问，优先生成 result 类型。"
        "对说明原因、分析过程、比较优劣、论证条件的小问，优先生成 reasoning 类型。"
        "reasoning 的 scoringPoints 必须是可观察、可命中的采分点，不能只是复述解析。"
        "评分依据草稿与展示小问不要求一一同构；一个展示小问可以拆成多个评分小项，也可以跨多个展示小问共享一个评分逻辑。"
        "请尽量补充 sourceQuestionLabels 或 sourceQuestionIndexes，说明每个评分小项来源于哪些展示小问。"
        "若存在明显的前置依赖关系，请使用 requires、blocking、partialPolicy 表达，而不是只写自然语言备注。"
        "所有 AI 生成内容都只是草稿，status 必须为 draft。"
        "输出必须且只能是一个合法 JSON 对象。"
    )


def generation_user_prompt(title: str, stem: str, reference_context: dict[str, Any], exam_context: dict[str, str]) -> str:
    if is_essay_question_type(exam_context):
        schema = {
            "subQuestions": [{"id": 1, "stem": "完成写作"}],
            "gradingRubricDraft": {
                "version": "v2",
                "status": "draft",
                "updatedBy": "ai",
                "updatedAt": "",
                "templateKey": "essay_rubric",
                "templateVersion": "v1",
                "totalScore": 20,
                "subQuestions": [
                    {
                        "label": "审题立意",
                        "prompt": "判断是否准确回应题目要求，观点是否明确。",
                        "questionType": "reasoning",
                        "maxScore": 5,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "requires": [],
                        "blocking": False,
                        "partialPolicy": "allow_partial",
                        "resultAnswer": "",
                        "resultAliases": [],
                        "resultGradingNotes": "",
                        "scoringPoints": [
                            {
                                "title": "准确回应题意",
                                "maxScore": 3,
                                "description": "没有跑题，能回应题目要求。",
                                "acceptableAliases": [],
                                "deductionNotes": "",
                                "strictness": "normal",
                                "requires": [],
                                "blocking": False,
                                "partialPolicy": "allow_partial",
                            }
                        ],
                    },
                    {
                        "label": "结构组织",
                        "prompt": "判断文章结构是否完整，段落层次是否清楚。",
                        "questionType": "reasoning",
                        "maxScore": 5,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "requires": [],
                        "blocking": False,
                        "partialPolicy": "allow_partial",
                        "resultAnswer": "",
                        "resultAliases": [],
                        "resultGradingNotes": "",
                        "scoringPoints": [],
                    },
                    {
                        "label": "论证内容",
                        "prompt": "判断论点、论据和论证展开是否充分。",
                        "questionType": "reasoning",
                        "maxScore": 6,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "requires": [],
                        "blocking": False,
                        "partialPolicy": "allow_partial",
                        "resultAnswer": "",
                        "resultAliases": [],
                        "resultGradingNotes": "",
                        "scoringPoints": [],
                    },
                    {
                        "label": "语言表达",
                        "prompt": "判断表达是否通顺准确，衔接是否自然。",
                        "questionType": "reasoning",
                        "maxScore": 4,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "requires": [],
                        "blocking": False,
                        "partialPolicy": "allow_partial",
                        "resultAnswer": "",
                        "resultAliases": [],
                        "resultGradingNotes": "",
                        "scoringPoints": [],
                    },
                ],
                "extension": {
                    "dimensions": [
                        {"key": "task_response", "label": "审题立意", "maxScore": 5},
                        {"key": "organization", "label": "结构组织", "maxScore": 5},
                        {"key": "argumentation", "label": "论证内容", "maxScore": 6},
                        {"key": "language", "label": "语言表达", "maxScore": 4},
                    ],
                    "styleNotes": ["优先判断是否跑题"],
                    "outline": {"expectedSections": ["开头", "主体", "结尾"]},
                },
            },
            "reviewWarnings": ["待人工复核：四维分值是否符合本题评分口径。"],
        }
        return (
            "请根据以下题目信息生成写作题评分依据草稿：\n"
            f"考试语境：{json.dumps(exam_context, ensure_ascii=False)}\n"
            f"题目标题：{json.dumps(title, ensure_ascii=False)}\n"
            f"题干：{json.dumps(stem, ensure_ascii=False)}\n"
            f"参考信息：{json.dumps(reference_context, ensure_ascii=False)}\n"
            "生成要求："
            "1. subQuestions 固定返回单个展示小问，内容为完成整篇写作任务。"
            "2. gradingRubricDraft 是待审核草稿，status 必须为 draft。"
            "3. 必须固定输出四个评分维度：审题立意、结构组织、论证内容、语言表达。"
            "4. 四个维度都必须是 reasoning 类型，不得输出 result 类型。"
            "5. 每个维度必须包含 prompt、maxScore、scoringPoints。"
            "6. totalScore 必须等于四个维度 maxScore 之和。"
            "7. extension.dimensions 必须与四个维度一一对应。"
            "8. extension.styleNotes 用于记录阅卷提醒；extension.outline.expectedSections 用于记录预期结构。"
            "9. sourceQuestionLabels/sourceQuestionIndexes 固定指向 (1)。"
            "10. 参考信息中的 referenceAnswer、analysis 都是显式输入，不要把 analysis 当成标准答案，也不要自行补出题目中未提供的新事实。"
            "11. reviewWarnings 要列出需要管理员重点复核的风险点，例如维度分值、跑题判断和结构要求是否合理。"
            "12. 只返回合法 JSON。\n"
            f"JSON 结构参考：{json.dumps(schema, ensure_ascii=False)}"
        )

    schema = {
        "subQuestions": [
            {"id": 1, "stem": "小问内容"}
        ],
        "gradingRubricDraft": {
            "version": "v1",
            "status": "draft",
            "updatedBy": "ai",
            "updatedAt": "",
            "totalScore": 10,
            "subQuestions": [
                {
                    "label": "(1)",
                    "prompt": "小问内容",
                    "questionType": "result",
                    "maxScore": 4,
                    "sourceQuestionLabels": ["(1)"],
                    "sourceQuestionIndexes": [1],
                    "requires": [],
                    "blocking": False,
                    "partialPolicy": "all_or_nothing",
                    "resultAnswer": "标准结果",
                    "resultAliases": ["等价写法"],
                    "resultGradingNotes": "结果型备注",
                    "scoringPoints": [],
                },
                {
                    "label": "(2)",
                    "prompt": "小问内容",
                    "questionType": "reasoning",
                    "maxScore": 6,
                    "sourceQuestionLabels": ["(2)"],
                    "sourceQuestionIndexes": [2],
                    "requires": [],
                    "blocking": False,
                    "partialPolicy": "allow_partial",
                    "resultAnswer": "",
                    "resultAliases": [],
                    "resultGradingNotes": "",
                    "scoringPoints": [
                        {
                            "title": "采分点",
                            "maxScore": 2,
                            "description": "命中说明",
                            "acceptableAliases": ["同义说法"],
                            "deductionNotes": "常见失分点",
                            "strictness": "normal",
                            "requires": [],
                            "blocking": False,
                            "partialPolicy": "allow_partial",
                        }
                    ],
                },
            ],
        },
        "reviewWarnings": [
            "待人工复核：某个展示小问可能被自动拆成多个评分小项。"
        ],
    }
    return (
        "请根据以下题目信息生成评分依据草稿：\n"
        f"考试语境：{json.dumps(exam_context, ensure_ascii=False)}\n"
        f"题目标题：{json.dumps(title, ensure_ascii=False)}\n"
        f"题干：{json.dumps(stem, ensure_ascii=False)}\n"
        f"参考信息：{json.dumps(reference_context, ensure_ascii=False)}\n"
        "生成要求："
        "1. 先识别整道题的全部小问，并输出完整 subQuestions。"
        "2. gradingRubricDraft 是待审核草稿，不是正式评分依据，status 必须为 draft。"
        "3. gradingRubricDraft.subQuestions 是评分小项，不要求和 subQuestions 一一等长，但必须通过 sourceQuestionLabels/sourceQuestionIndexes 明确关联来源。"
        "4. gradingRubricDraft.subQuestions[].prompt 要描述评分小项本身，不需要承担展示小问的全部职责。"
        "5. totalScore 应尽量与各评分小项 maxScore 之和一致。"
        "6. result 类型只在最终结果可被明确核对时使用。"
        "7. reasoning 类型必须给出 scoringPoints，且每个 scoringPoint 包含 title、description、maxScore。"
        "8. 若存在明显前置依赖，请填写 requires、blocking、partialPolicy。"
        "9. 参考信息中的 referenceAnswer、analysis 都是显式输入，不要把 analysis 当成标准答案，也不要自行补出题目中未提供的新答案。"
        "10. reviewWarnings 要列出需要管理员重点复核的风险点，例如自动拆问风险、结果型标准答案不够明确、分值分布异常。"
        "11. 若无法识别出任何可用小问，应返回空 subQuestions 与空 gradingRubricDraft.subQuestions。"
        "12. 只返回合法 JSON。\n"
        f"JSON 结构参考：{json.dumps(schema, ensure_ascii=False)}"
    )


def parse_generated_sub_questions(raw_items: Any, grading_rubric: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        parsed_sub_questions = parse_sub_questions(raw_items)
    except ValueError:
        parsed_sub_questions = []
    if parsed_sub_questions:
        return parsed_sub_questions

    rubric_items = grading_rubric.get("subQuestions") if isinstance(grading_rubric, dict) else []
    derived: list[dict[str, Any]] = []
    if isinstance(rubric_items, list):
        for index, item in enumerate(rubric_items, start=1):
            if not isinstance(item, dict):
                continue
            stem = str(item.get("prompt") or "").strip()
            if not stem:
                continue
            derived.append({"id": index, "stem": stem})
    return derived


def ensure_essay_display_sub_questions(
    sub_questions: list[dict[str, Any]],
    exam_context: dict[str, str],
) -> list[dict[str, Any]]:
    if not is_essay_question_type(exam_context):
        return sub_questions
    return [{"id": 1, "stem": "完成写作"}]


def align_grading_rubric_links(
    sub_questions: list[dict[str, Any]], grading_rubric: dict[str, Any]
) -> dict[str, Any]:
    rubric_items = grading_rubric.get("subQuestions") if isinstance(grading_rubric, dict) else None
    if not isinstance(rubric_items, list):
        return grading_rubric

    label_lookup = {f"({index})": item for index, item in enumerate(sub_questions, start=1)}
    aligned_items: list[dict[str, Any]] = []
    for index, item in enumerate(rubric_items):
        if not isinstance(item, dict):
            continue
        aligned_item = dict(item)
        source_indexes = aligned_item.get("sourceQuestionIndexes") if isinstance(aligned_item.get("sourceQuestionIndexes"), list) else []
        source_labels = aligned_item.get("sourceQuestionLabels") if isinstance(aligned_item.get("sourceQuestionLabels"), list) else []
        if not source_indexes and index < len(sub_questions):
            aligned_item["sourceQuestionIndexes"] = [index + 1]
        if not source_labels:
            labels: list[str] = []
            for item_index in aligned_item.get("sourceQuestionIndexes") or []:
                labels.append(f"({item_index})")
            aligned_item["sourceQuestionLabels"] = labels
        if not str(aligned_item.get("prompt") or "").strip():
            first_label = next(iter(aligned_item.get("sourceQuestionLabels") or []), "")
            linked_item = label_lookup.get(str(first_label))
            if linked_item:
                aligned_item["prompt"] = str(linked_item.get("stem") or "").strip()
        aligned_items.append(aligned_item)

    return {
        **grading_rubric,
        "subQuestions": aligned_items,
    }


def collect_generation_review_warnings(
    *,
    sub_questions: list[dict[str, Any]],
    grading_rubric_draft: dict[str, Any],
    raw_warnings: Any,
    exam_context: dict[str, str],
) -> list[str]:
    warnings: list[str] = []
    if isinstance(raw_warnings, list):
        warnings.extend(str(item or "").strip() for item in raw_warnings if str(item or "").strip())
    elif str(raw_warnings or "").strip():
        warnings.append(str(raw_warnings).strip())

    rubric_items = grading_rubric_draft.get("subQuestions") if isinstance(grading_rubric_draft, dict) else []
    if not sub_questions:
        warnings.append("AI 未识别出可用展示小问，请重点检查题干是否完整。")

    if isinstance(rubric_items, list):
        total_score = float(grading_rubric_draft.get("totalScore") or 0)
        sum_score = sum(float(item.get("maxScore") or 0) for item in rubric_items if isinstance(item, dict))
        if rubric_items and abs(total_score - sum_score) > 0.01:
            warnings.append("草稿总分与各评分小项分值之和不一致，请人工复核。")

        if is_essay_question_type(exam_context):
            expected_labels = ["审题立意", "结构组织", "论证内容", "语言表达"]
            actual_labels = [str(item.get("label") or "").strip() for item in rubric_items if isinstance(item, dict)]
            if actual_labels != expected_labels:
                warnings.append("写作题评分维度不是固定四维顺序，请人工复核。")
            extension = grading_rubric_draft.get("extension") if isinstance(grading_rubric_draft.get("extension"), dict) else {}
            dimensions = extension.get("dimensions") if isinstance(extension.get("dimensions"), list) else []
            if len(dimensions) != 4:
                warnings.append("写作题 extension.dimensions 不完整，请人工复核。")

        for item in rubric_items:
            if not isinstance(item, dict):
                continue
            label = str(item.get("label") or "某个评分小项").strip() or "某个评分小项"
            if not (item.get("sourceQuestionIndexes") or item.get("sourceQuestionLabels")):
                warnings.append(f"{label} 尚未明确关联到展示小问，请人工补充来源关系。")
            if str(item.get("questionType") or "").strip() == "result" and not str(item.get("resultAnswer") or "").strip():
                warnings.append(f"{label} 被识别为结果型，但标准结果仍不明确。")
            if str(item.get("questionType") or "").strip() == "reasoning":
                scoring_points = item.get("scoringPoints") if isinstance(item.get("scoringPoints"), list) else []
                if not scoring_points:
                    warnings.append(f"{label} 被识别为说理型，但还没有可执行的采分点。")
                for point in scoring_points:
                    if not isinstance(point, dict):
                        continue
                    description = str(point.get("description") or "").strip()
                    if description and len(description) < 8:
                        warnings.append(f"{label} 的采分点“{str(point.get('title') or '').strip() or '未命名'}”说明偏短，请复核是否过于笼统。")

    return list(dict.fromkeys(warnings))


def generate_grading_rubric(
    *,
    exam_code: str,
    section: str,
    question_type: str,
    title: str,
    stem: str,
    answer: str,
    analysis: str,
) -> tuple[list[dict[str, Any]], dict[str, Any], list[str], dict[str, Any]]:
    if not settings.rubric_generation_api_key:
        raise RuntimeError("后端尚未配置 RUBRIC_GENERATION_API_KEY。")

    reference_context = build_reference_context(answer, analysis)
    exam_context = build_exam_rubric_context(exam_code=exam_code, section=section, question_type=question_type)
    if not str(stem or "").strip():
        raise ValueError("题干不能为空。")
    if not (reference_context["referenceAnswer"] or reference_context["analysis"]):
        raise ValueError("请至少提供参考答案或解析后再生成评分依据。")

    payload = {
        "model": settings.rubric_generation_model,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": generation_system_prompt(exam_context)},
            {"role": "user", "content": generation_user_prompt(title, stem, reference_context, exam_context)},
        ],
    }

    headers = {
        "Authorization": f"Bearer {settings.rubric_generation_api_key}",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=settings.rubric_generation_timeout_seconds) as client:
        response = client.post(
            f"{settings.rubric_generation_base_url.rstrip('/')}/chat/completions",
            headers=headers,
            json=payload,
        )

    response_payload = response.json() if response.content else {}
    if response.status_code >= 400:
        detail = response_payload.get("error", {}).get("message") or response_payload.get("detail") or "评分依据生成失败"
        raise RuntimeError(str(detail))

    raw_text = ""
    choices = response_payload.get("choices") if isinstance(response_payload, dict) else None
    if isinstance(choices, list) and choices:
        raw_text = str(((choices[0] or {}).get("message") or {}).get("content") or "")

    parsed = extract_json_object(raw_text)
    raw_rubric = parsed.get("gradingRubricDraft") if isinstance(parsed.get("gradingRubricDraft"), dict) else parsed.get("gradingRubric")
    if not isinstance(raw_rubric, dict):
        raw_rubric = parsed if isinstance(parsed, dict) else {}
    grading_rubric_draft = parse_grading_rubric(
        raw_rubric,
        default_status="draft",
        template_key=str(exam_context.get("rubricTemplateKey") or "").strip(),
        template_version=str(exam_context.get("rubricVersion") or "").strip(),
        question_type=question_type,
    )
    if grading_rubric_draft:
        grading_rubric_draft["status"] = "draft"
        grading_rubric_draft["updatedBy"] = grading_rubric_draft.get("updatedBy") or "ai"
    sub_questions = ensure_essay_display_sub_questions(
        parse_generated_sub_questions(parsed.get("subQuestions"), grading_rubric_draft),
        exam_context,
    )
    grading_rubric_draft = align_grading_rubric_links(sub_questions, grading_rubric_draft)
    review_warnings = collect_generation_review_warnings(
        sub_questions=sub_questions,
        grading_rubric_draft=grading_rubric_draft,
        raw_warnings=parsed.get("reviewWarnings"),
        exam_context=exam_context,
    )
    return sub_questions, grading_rubric_draft, review_warnings, {
        "parsedJson": parsed,
        "rawResponseText": raw_text,
        "model": settings.rubric_generation_model,
        "baseUrl": settings.rubric_generation_base_url,
        "requestId": response.headers.get("x-request-id", ""),
    }
