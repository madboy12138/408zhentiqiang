"""用户笔记服务。

按 `(user, examCode, pointId)` 维护一篇 Markdown 笔记，为专项训练页的"我的笔记"
第三 mode 提供读写接口。返回体使用 camelCase 与 `updatedAt` 毫秒时间戳，以便
前端复用统一的保存状态芯片显示。
"""

from datetime import UTC

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserNote

CONTENT_MAX_BYTES = 20 * 1024


def _to_ms(dt) -> int | None:
    if dt is None:
        return None
    return int(dt.replace(tzinfo=UTC).timestamp() * 1000)


def _serialize(note: UserNote | None, *, exam_code: str, point_id: str) -> dict:
    if note is None:
        return {
            "examCode": exam_code,
            "pointId": point_id,
            "contentMarkdown": "",
            "updatedAt": None,
        }
    return {
        "examCode": note.exam_code,
        "pointId": note.point_id,
        "contentMarkdown": note.content_markdown or "",
        "updatedAt": _to_ms(note.updated_at),
    }


def _find(db: Session, *, user_id: int, exam_code: str, point_id: str) -> UserNote | None:
    return db.execute(
        select(UserNote).where(
            UserNote.user_id == user_id,
            UserNote.exam_code == exam_code,
            UserNote.point_id == point_id,
        )
    ).scalar_one_or_none()


def get_or_empty(db: Session, *, user: User, exam_code: str, point_id: str) -> dict:
    note = _find(db, user_id=user.id, exam_code=exam_code, point_id=point_id)
    return _serialize(note, exam_code=exam_code, point_id=point_id)


def upsert(
    db: Session,
    *,
    user: User,
    exam_code: str,
    point_id: str,
    content_markdown: str,
) -> dict:
    text = content_markdown or ""
    if len(text.encode("utf-8")) > CONTENT_MAX_BYTES:
        raise ValueError("笔记内容超出 20KB 上限。")

    note = _find(db, user_id=user.id, exam_code=exam_code, point_id=point_id)
    if note is None:
        note = UserNote(
            user_id=user.id,
            exam_code=exam_code,
            point_id=point_id,
            content_markdown=text,
        )
        db.add(note)
    else:
        note.content_markdown = text

    db.commit()
    db.refresh(note)
    return _serialize(note, exam_code=exam_code, point_id=point_id)
