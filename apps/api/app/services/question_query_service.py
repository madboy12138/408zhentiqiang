"""题库查询服务。

学习端和管理端都会依赖这里做题目检索。查询原则尽量保持简单直接：
按年份、科目、关键词过滤，并统一返回序列化后的题目结构。
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Question
from app.services.question_serializers import serialize_question
from app.services.service_errors import NotFoundError


def list_question_years(db: Session, *, exam_code: str) -> dict:
    years = db.scalars(
        select(Question.year).where(Question.exam_code == exam_code).distinct().order_by(Question.year.desc())
    ).all()
    return {"years": years}


def list_questions(
    db: Session,
    *,
    exam_code: str,
    year: int | None = None,
    section: str | None = None,
    keyword: str | None = None,
    limit: int = 200,
) -> dict:
    stmt = select(Question).where(Question.exam_code == exam_code)
    if year is not None:
        stmt = stmt.where(Question.year == year)
    if section:
        stmt = stmt.where(Question.section == section)
    if keyword:
        # 关键词同时匹配标题和题干，优先满足录题管理与学习端检索的直觉预期。
        like_keyword = f"%{keyword.strip()}%"
        stmt = stmt.where(Question.title.like(like_keyword) | Question.stem.like(like_keyword))

    # 这里的 limit 是软上限，避免管理端无过滤条件时一次性把整库全拉出来。
    items = db.scalars(stmt.order_by(Question.year.desc(), Question.question_id.asc()).limit(limit)).all()
    return {
        "filters": {"examCode": exam_code, "year": year, "section": section, "keyword": keyword},
        "total": len(items),
        "items": [serialize_question(item) for item in items],
    }


def list_questions_by_uids(db: Session, *, exam_code: str, question_uids: list[str]) -> dict:
    requested_uids = []
    seen_uids = set()
    for item in question_uids:
        normalized_uid = str(item or "").strip()
        if not normalized_uid or normalized_uid in seen_uids:
            continue
        requested_uids.append(normalized_uid)
        seen_uids.add(normalized_uid)

    if not requested_uids:
        return {"items": []}

    items = db.scalars(
        select(Question).where(Question.exam_code == exam_code, Question.question_uid.in_(requested_uids))
    ).all()
    item_map = {str(item.question_uid or "").strip(): item for item in items}
    return {
        "items": [
            serialize_question(item_map[question_uid])
            for question_uid in requested_uids
            if question_uid in item_map
        ],
    }


def get_question_detail(db: Session, *, exam_code: str, question_id: int, year: int) -> dict:
    stmt = select(Question).where(Question.exam_code == exam_code, Question.question_id == question_id)
    item = db.scalar(stmt.where(Question.year == year))

    if not item:
        raise NotFoundError("题目不存在")
    return serialize_question(item)
