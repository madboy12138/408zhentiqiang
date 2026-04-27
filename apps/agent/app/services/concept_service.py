from __future__ import annotations

import asyncio
import json
from uuid import uuid4

from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import AGENT_DEFAULT_TASK, llm_task_model, settings
from app.core.time import now_utc
from app.models import ConceptExplanation
from app.services import deepseek
from app.services.syllabus_service import SyllabusPoint


CONCEPT_PROMPT_VERSION = "1.1"


def _run_json_completion(messages: list[dict], *, timeout_seconds: int) -> dict:
    return asyncio.run(
        deepseek.chat_completion_json(
            messages=messages,
            timeout_seconds=timeout_seconds,
            temperature=0.2,
            task=AGENT_DEFAULT_TASK,
        )
    )


def generate_concept_explanation_via_llm(*, point: SyllabusPoint) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "你是一名 408 考研学习 Agent。请为给定知识点生成通用讲解，返回 JSON object："
                "{\"explanation_md\":\"...\"}。explanation_md 必须是中文 Markdown，3-5 段，"
                f"每段不超过 {int(settings.concept_explanation_segment_max_chars)} 字；"
                "可以使用 KaTeX 公式和代码围栏；不要加入题单、视频或计划建议。"
            ),
        },
        {
            "role": "user",
            "content": json.dumps(point, ensure_ascii=False, separators=(",", ":")),
        },
    ]
    raw = _run_json_completion(
        messages,
        timeout_seconds=int(settings.concept_explanation_llm_timeout_seconds),
    )
    explanation_md = str(raw.get("explanation_md") or "").strip()
    if not explanation_md:
        raise deepseek.DeepSeekError("invalid_json", "LLM 未返回 explanation_md")
    return explanation_md


def _build_explanation(*, point: SyllabusPoint, explanation_md: str, is_shared: bool) -> ConceptExplanation:
    return ConceptExplanation(
        id=uuid4(),
        point_id=point["point_id"],
        point_name=point["name"],
        subject=point["subject"],
        chapter=point["chapter"],
        explanation_md=explanation_md,
        model=llm_task_model(AGENT_DEFAULT_TASK),
        prompt_version=CONCEPT_PROMPT_VERSION,
        is_shared=is_shared,
        generated_at=now_utc(),
    )


def fetch_or_generate_concept_explanation(
    db: Session,
    *,
    point: SyllabusPoint,
    force_refresh: bool = False,
) -> tuple[ConceptExplanation, bool]:
    if not force_refresh:
        cached = db.scalar(
            select(ConceptExplanation)
            .where(
                and_(
                    ConceptExplanation.point_id == point["point_id"],
                    ConceptExplanation.is_shared.is_(True),
                )
            )
            .limit(1)
        )
        if cached is not None:
            return cached, True

    explanation_md = generate_concept_explanation_via_llm(point=point)
    explanation = _build_explanation(point=point, explanation_md=explanation_md, is_shared=not force_refresh)
    if force_refresh:
        return explanation, False

    try:
        with db.begin_nested():
            db.add(explanation)
            db.flush()
        return explanation, False
    except IntegrityError:
        cached = db.scalar(
            select(ConceptExplanation)
            .where(
                and_(
                    ConceptExplanation.point_id == point["point_id"],
                    ConceptExplanation.is_shared.is_(True),
                )
            )
            .limit(1)
        )
        if cached is None:
            raise
        return cached, True
