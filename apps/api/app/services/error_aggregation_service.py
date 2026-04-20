"""错题聚合服务。

按 `pointId` 为单位聚合当前用户在指定考试下的错题，供讲解面板下方展示使用。

实现现状（与 `docs/strategy/训练中心讲解与可编辑笔记改造方案.md` §6.3 对齐）：
IA Phase 3 之前，`wrong_book_items` 没有 `point_id` 字段，因此在 Python 侧按
`questions.point_ids`（JSON 数组）做 membership 过滤。数据规模可控时足以使用。
"""

from datetime import UTC
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Question, User, WrongBookItem

DEFAULT_RECENT_LIMIT = 10
SNIPPET_MAX_LENGTH = 80


def _snippet(stem: str) -> str:
    text = (stem or "").strip().replace("\n", " ")
    if len(text) <= SNIPPET_MAX_LENGTH:
        return text
    return text[:SNIPPET_MAX_LENGTH].rstrip() + "…"


def _to_ms(dt) -> int:
    return int(dt.replace(tzinfo=UTC).timestamp() * 1000)


def _build_error_center_url(*, exam_code: str, point_id: str) -> str:
    query = urlencode({"exam": exam_code, "pointId": point_id})
    return f"/wrong-book?{query}"


def list_errors_by_point(
    db: Session,
    *,
    user: User,
    exam_code: str,
    point_id: str,
    limit: int = DEFAULT_RECENT_LIMIT,
) -> dict:
    rows = db.execute(
        select(WrongBookItem, Question)
        .join(Question, Question.question_uid == WrongBookItem.question_uid)
        .where(
            WrongBookItem.user_id == user.id,
            WrongBookItem.exam_code == exam_code,
        )
        .order_by(WrongBookItem.last_triggered_at.desc())
    ).all()

    matched: list[tuple[WrongBookItem, Question]] = []
    for item, question in rows:
        point_ids = question.point_ids or []
        if point_id in point_ids:
            matched.append((item, question))

    recent = matched[:limit]

    return {
        "pointId": point_id,
        "examCode": exam_code,
        "totalErrors": len(matched),
        "recentErrors": [
            {
                "questionUid": item.question_uid,
                "year": item.year,
                "questionSnippet": _snippet(question.stem),
                "lastWrongAt": _to_ms(item.last_triggered_at),
                "count": item.count,
            }
            for item, question in recent
        ],
        "goToErrorCenterUrl": _build_error_center_url(exam_code=exam_code, point_id=point_id),
    }
