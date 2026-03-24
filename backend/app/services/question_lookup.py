"""题目身份查找辅助工具。

项目正在从 `year + question_id` 逐步迁移到稳定的 `question_uid` 身份。
这里封装统一的查找与建图逻辑，避免各个 service 自己重复写兼容分支。
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Question


def normalize_question_uid(question_uid: str | None = None) -> str:
    return str(question_uid or "").strip()


def find_question_by_identity(
    db: Session,
    *,
    question_uid: str | None = None,
    year: int | None = None,
    question_id: int | None = None,
) -> Question | None:
    normalized_uid = normalize_question_uid(question_uid)
    if normalized_uid:
        # 新链路优先走 question_uid，确保题目迁移后仍能命中同一业务实体。
        return db.scalar(select(Question).where(Question.question_uid == normalized_uid))

    if year is None or question_id is None:
        return None

    # 旧链路兜底：仅在没有 question_uid 时回退到 year/question_id 组合查找。
    return db.scalar(
        select(Question).where(
            Question.year == int(year),
            Question.question_id == int(question_id),
        )
    )


def build_question_lookup_maps(questions: list[Question]) -> tuple[dict[str, Question], dict[tuple[int, int], Question]]:
    # 同时返回 uid 映射和 legacy 映射，方便统计/聚合逻辑按新旧身份双轨兼容。
    return (
        {str(item.question_uid or "").strip(): item for item in questions if str(item.question_uid or "").strip()},
        {(int(item.year), int(item.question_id)): item for item in questions},
    )
