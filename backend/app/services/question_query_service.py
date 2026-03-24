"""题库查询服务。

学习端和管理端都会依赖这里做题目检索。查询原则尽量保持简单直接：
按年份、科目、关键词过滤，并统一返回序列化后的题目结构。
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Question
from app.services.question_serializers import serialize_question
from app.services.service_errors import NotFoundError


def list_question_years(db: Session) -> dict:
    years = db.scalars(select(Question.year).distinct().order_by(Question.year.desc())).all()
    return {"years": years}


def list_questions(
    db: Session,
    *,
    year: int | None = None,
    subject: str | None = None,
    keyword: str | None = None,
    limit: int = 200,
) -> dict:
    stmt = select(Question)
    if year is not None:
        stmt = stmt.where(Question.year == year)
    if subject:
        stmt = stmt.where(Question.subject == subject)
    if keyword:
        # 关键词同时匹配标题和题干，优先满足录题管理与学习端检索的直觉预期。
        like_keyword = f"%{keyword.strip()}%"
        stmt = stmt.where(Question.title.like(like_keyword) | Question.stem.like(like_keyword))

    # 这里的 limit 是软上限，避免管理端无过滤条件时一次性把整库全拉出来。
    items = db.scalars(stmt.order_by(Question.year.desc(), Question.question_id.asc()).limit(limit)).all()
    return {
        "filters": {"year": year, "subject": subject, "keyword": keyword},
        "total": len(items),
        "items": [serialize_question(item) for item in items],
    }


def get_question_detail(db: Session, *, question_id: int, year: int | None = None) -> dict:
    stmt = select(Question).where(Question.question_id == question_id)
    if year is not None:
        item = db.scalar(stmt.where(Question.year == year))
    else:
        # 未显式带 year 时，默认返回该题号下最新年份的一道题，兼容旧调用方式。
        item = db.scalar(stmt.order_by(Question.year.desc()))

    if not item:
        raise NotFoundError("题目不存在")
    return serialize_question(item)
