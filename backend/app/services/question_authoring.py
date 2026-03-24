"""录题场景下 Markdown 与数据库之间的转换辅助工具。

管理端会把题目写回 Markdown 源文件，而运行时接口读取的是数据库中的规范化行。
这里负责让这两种表示始终通过同一套校验与转换流程保持一致。
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.question_identity import generate_question_uid
from app.models import Question, UserAnswerSubmission, UserQuestionTag, WrongBookItem

SUBJECT_SET = {"ds", "co", "os", "cn"}
TYPE_SET = {"choice", "subjective"}
SECTION_ALIAS = {
    "题干": "stem",
    "stem": "stem",
    "解析": "analysis",
    "analysis": "analysis",
}
backend_root = Path(__file__).resolve().parents[2]
DEFAULT_QUESTION_SOURCE_ROOT = backend_root.parent / "my-vue-app" / "content" / "questions"


def normalize_line_endings(text: str = "") -> str:
    return str(text).replace("\r\n", "\n")


def parse_front_matter(raw_text: str, source_label: str) -> tuple[dict, str]:
    normalized = normalize_line_endings(raw_text)
    if not normalized.startswith("---\n"):
        raise ValueError(f"{source_label} 缺少 front matter")

    end_index = normalized.find("\n---\n", 4)
    if end_index < 0:
        raise ValueError(f"{source_label} front matter 结束标记缺失")

    yaml_text = normalized[4:end_index]
    body = normalized[end_index + 5 :]
    data = yaml.safe_load(yaml_text) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{source_label} front matter 必须是对象")

    return data, body


def parse_sections(markdown: str) -> dict[str, str]:
    content = normalize_line_endings(markdown).strip()
    if not content:
        return {"stem": "", "analysis": ""}

    heading_re = re.compile(r"^##\s+(.+)$", flags=re.MULTILINE)
    headings = list(heading_re.finditer(content))
    if not headings:
        return {"stem": content, "analysis": ""}

    sections: dict[str, str] = {}
    for index, current in enumerate(headings):
        next_heading = headings[index + 1] if index + 1 < len(headings) else None
        raw_title = (current.group(1) or "").strip()
        title = SECTION_ALIAS.get(raw_title, raw_title.lower())

        start = current.end()
        end = next_heading.start() if next_heading else len(content)
        body = content[start:end].strip()
        sections[title] = body

    return {
        "stem": sections.get("stem", ""),
        "analysis": sections.get("analysis", ""),
    }


def parse_point_ids(raw_value) -> list[str]:
    if isinstance(raw_value, str):
        tokens = re.split(r"[\s,，;；]+", raw_value)
    elif isinstance(raw_value, list):
        tokens = raw_value
    else:
        tokens = []

    normalized: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        point_id = str(token or "").strip()
        if not point_id or point_id in seen:
            continue
        normalized.append(point_id)
        seen.add(point_id)
    return normalized


def parse_options(raw_options) -> list[dict]:
    if raw_options is None:
        return []
    if not isinstance(raw_options, list):
        raise ValueError("options 必须是数组")

    options: list[dict] = []
    seen_keys: set[str] = set()
    for index, item in enumerate(raw_options):
        if not isinstance(item, dict):
            raise ValueError(f"options[{index}] 必须是对象")
        key = str(item.get("key") or "").strip().upper()
        text = str(item.get("text") or "").strip()
        if not key and not text:
            continue
        if not key or not text:
            raise ValueError(f"options[{index}] 必须同时包含 key 和 text")
        if key in seen_keys:
            raise ValueError(f"options[{index}] 的 key 重复：{key}")
        options.append({"key": key, "text": text})
        seen_keys.add(key)
    return options


def parse_sub_questions(raw_value) -> list[dict]:
    if raw_value in (None, "", []):
        return []

    normalized: list[dict] = []

    if isinstance(raw_value, str):
        items = [line.strip() for line in normalize_line_endings(raw_value).split("\n") if line.strip()]
        for index, stem in enumerate(items, start=1):
            normalized.append({"id": index, "stem": stem})
        return normalized

    if not isinstance(raw_value, list):
        raise ValueError("subQuestions 必须是数组")

    for index, item in enumerate(raw_value, start=1):
        if isinstance(item, str):
            stem = item.strip()
            if not stem:
                continue
            normalized.append({"id": index, "stem": stem})
            continue

        if not isinstance(item, dict):
            raise ValueError(f"subQuestions[{index - 1}] 必须是对象")

        stem = str(item.get("stem") or item.get("title") or "").strip()
        if not stem:
            raise ValueError(f"subQuestions[{index - 1}] 缺少 stem")

        entry = {"id": int(item.get("id") or index), "stem": stem}
        answer = str(item.get("answer") or "").strip()
        if answer:
            entry["answer"] = answer
        normalized.append(entry)

    return normalized


def build_question_row_from_source(
    data: dict,
    *,
    stem: str,
    analysis: str,
    source_label: str,
    expected_year: int | None = None,
) -> dict:
    # 这里是 Markdown 导入和管理端草稿保存共用的 schema 入口，
    # 所有录题路径都会经过同一套校验规则。
    question_id = int(data.get("id") or data.get("questionId") or 0)
    year = int(data.get("year") or expected_year or 0)
    question_type = str(data.get("type") or "").strip()
    subject = str(data.get("subject") or "").strip()
    title = str(data.get("title") or "").strip()
    point_ids = parse_point_ids(data.get("pointIds") or data.get("point_ids") or [])
    stem_text = str(stem or "").strip()
    analysis_text = str(analysis or data.get("analysis") or "").strip()

    if question_id <= 0:
        raise ValueError(f"{source_label} 缺少合法 id")
    if year <= 0:
        raise ValueError(f"{source_label} 缺少合法 year")
    if question_type not in TYPE_SET:
        raise ValueError(f"{source_label} type 必须是 choice/subjective")
    if subject not in SUBJECT_SET:
        raise ValueError(f"{source_label} subject 必须是 ds/co/os/cn")
    if not title:
        raise ValueError(f"{source_label} title 不能为空")
    if not point_ids:
        raise ValueError(f"{source_label} pointIds 不能为空")
    if not stem_text:
        raise ValueError(f"{source_label} 必须包含题干")

    options: list[dict] = []
    answer = ""
    sub_questions: list[dict] = []

    if question_type == "choice":
        options = parse_options(data.get("options"))
        answer = str(data.get("answer") or "").strip().upper()
        if len(options) < 2:
            raise ValueError(f"{source_label} 选择题 options 至少 2 项")
        option_keys = {item["key"] for item in options}
        if answer not in option_keys:
            raise ValueError(f"{source_label} answer 必须命中 options.key")
    else:
        sub_questions = parse_sub_questions(data.get("subQuestions") or data.get("sub_questions"))

    return {
        "year": year,
        "question_id": question_id,
        "type": question_type,
        "subject": subject,
        "title": title,
        "stem": stem_text,
        "analysis": analysis_text,
        "point_ids": point_ids,
        "options": options,
        "answer": answer,
        "sub_questions": sub_questions,
    }


def validate_and_transform_file(file_path: Path, expected_year: int) -> dict:
    raw_text = file_path.read_text(encoding="utf-8")
    data, markdown_body = parse_front_matter(raw_text, str(file_path))
    sections = parse_sections(markdown_body)
    return build_question_row_from_source(
        data,
        stem=sections["stem"],
        analysis=sections.get("analysis", ""),
        source_label=str(file_path),
        expected_year=expected_year,
    )


def validate_and_transform_payload(payload: dict) -> dict:
    data = {
        "id": payload.get("questionId") or payload.get("id"),
        "year": payload.get("year"),
        "type": payload.get("type"),
        "subject": payload.get("subject"),
        "title": payload.get("title"),
        "pointIds": payload.get("pointIds"),
        "options": payload.get("options"),
        "answer": payload.get("answer"),
        "subQuestions": payload.get("subQuestions"),
    }
    return build_question_row_from_source(
        data,
        stem=str(payload.get("stem") or ""),
        analysis=str(payload.get("analysis") or ""),
        source_label="录题草稿",
    )


def build_question_markdown(row: dict) -> str:
    front_matter = {
        "id": row["question_id"],
        "year": row["year"],
        "type": row["type"],
        "subject": row["subject"],
        "title": row["title"],
        "pointIds": row["point_ids"],
    }

    if row["type"] == "choice":
        front_matter["options"] = row["options"]
        front_matter["answer"] = row["answer"]
    elif row["sub_questions"]:
        front_matter["subQuestions"] = row["sub_questions"]

    yaml_text = yaml.safe_dump(
        front_matter,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    ).strip()

    stem = row["stem"].strip()
    analysis = row["analysis"].strip()

    body_parts = [
        f"---\n{yaml_text}\n---",
        "## 题干",
        stem,
        "## 解析",
        analysis,
    ]
    markdown = "\n\n".join(body_parts).strip() + "\n"
    # 生成后的 Markdown 会立刻再走一遍解析和校验，
    # 避免写出一份之后导入流程反而无法接受的源文件。
    metadata, body = parse_front_matter(markdown, "生成的 Markdown")
    sections = parse_sections(body)
    validated = build_question_row_from_source(
        metadata,
        stem=sections["stem"],
        analysis=sections["analysis"],
        source_label="生成的 Markdown",
    )
    if validated["question_id"] != row["question_id"] or validated["year"] != row["year"]:
        raise ValueError("生成的 Markdown 与原始题目数据不一致")
    return markdown


def save_question_markdown(
    row: dict,
    *,
    overwrite: bool = True,
    source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT,
) -> tuple[Path, str]:
    year_dir = source_root / str(row["year"])
    year_dir.mkdir(parents=True, exist_ok=True)
    file_path = year_dir / f"{row['question_id']}.md"
    if file_path.exists() and not overwrite:
        raise FileExistsError(f"{file_path} 已存在，请开启“覆盖同名源文件”后重试")

    markdown = build_question_markdown(row)
    file_path.write_text(markdown, encoding="utf-8")
    return file_path, markdown


def get_question_source_path(
    year: int,
    question_id: int,
    *,
    source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT,
) -> Path:
    return source_root / str(year) / f"{question_id}.md"


def write_question_markdown_to_path(
    row: dict,
    file_path: Path,
    *,
    overwrite: bool = True,
) -> str:
    if file_path.exists() and not overwrite:
        raise FileExistsError(f"{file_path} 已存在，请开启“覆盖同名源文件”后重试")

    file_path.parent.mkdir(parents=True, exist_ok=True)
    markdown = build_question_markdown(row)
    file_path.write_text(markdown, encoding="utf-8")
    return markdown


def build_question_row_from_model(question: Question) -> dict:
    return {
        "question_uid": question.question_uid,
        "year": question.year,
        "question_id": question.question_id,
        "type": question.type,
        "subject": question.subject,
        "title": question.title,
        "stem": question.stem,
        "analysis": question.analysis,
        "point_ids": list(question.point_ids or []),
        "options": list(question.options or []),
        "answer": question.answer or "",
        "sub_questions": list(question.sub_questions or []),
    }


def sync_related_question_identity(
    db: Session,
    *,
    question_uid: str,
    year: int,
    question_id: int,
) -> dict:
    counters = {
        "tags": 0,
        "wrongBookItems": 0,
        "submissions": 0,
    }

    for item in db.scalars(select(UserQuestionTag).where(UserQuestionTag.question_uid == question_uid)).all():
        item.year = year
        item.question_id = question_id
        db.add(item)
        counters["tags"] += 1

    for item in db.scalars(select(WrongBookItem).where(WrongBookItem.question_uid == question_uid)).all():
        item.year = year
        item.question_id = question_id
        db.add(item)
        counters["wrongBookItems"] += 1

    for item in db.scalars(select(UserAnswerSubmission).where(UserAnswerSubmission.question_uid == question_uid)).all():
        item.year = year
        item.question_id = question_id
        db.add(item)
        counters["submissions"] += 1

    return counters


def upsert_question_row(db: Session, row: dict) -> tuple[str, Question]:
    stmt = select(Question).where(
        Question.year == row["year"],
        Question.question_id == row["question_id"],
    )
    existing = db.scalar(stmt)
    if existing:
        existing.type = row["type"]
        existing.subject = row["subject"]
        existing.title = row["title"]
        existing.stem = row["stem"]
        existing.analysis = row["analysis"]
        existing.point_ids = row["point_ids"]
        existing.options = row["options"]
        existing.answer = row["answer"]
        existing.sub_questions = row["sub_questions"]
        db.add(existing)
        db.flush()
        return "updated", existing

    question = Question(question_uid=generate_question_uid(), **row)
    db.add(question)
    db.flush()
    return "inserted", question


def update_question_row(
    db: Session,
    *,
    question_uid: str,
    row: dict,
    source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT,
) -> tuple[Question, dict]:
    existing = db.scalar(select(Question).where(Question.question_uid == question_uid))
    if not existing:
        raise ValueError("题目不存在")

    old_year = existing.year
    old_question_id = existing.question_id
    identity_changed = old_year != row["year"] or old_question_id != row["question_id"]

    collision = db.scalar(
        select(Question).where(
            Question.year == row["year"],
            Question.question_id == row["question_id"],
            Question.question_uid != question_uid,
        )
    )
    if collision:
        raise ValueError(f"{row['year']} 年第 {row['question_id']} 题已存在，请调整目标题号后再保存")

    old_path = get_question_source_path(old_year, old_question_id, source_root=source_root)
    new_path = get_question_source_path(row["year"], row["question_id"], source_root=source_root)

    if identity_changed and new_path.exists() and old_path.resolve() != new_path.resolve():
        raise FileExistsError(f"{new_path} 已存在，请先处理该源文件后再迁移")

    merged_row = {
        "question_uid": existing.question_uid,
        **row,
    }
    # 先写 Markdown 文件，让路径冲突尽早失败，避免数据库已经改了、
    # 文件却落不下去；如果题目标识变了，再继续同步关联数据。
    markdown = write_question_markdown_to_path(merged_row, new_path, overwrite=True)

    if identity_changed and old_path.exists() and old_path.resolve() != new_path.resolve():
        old_path.unlink(missing_ok=True)

    existing.year = row["year"]
    existing.question_id = row["question_id"]
    existing.type = row["type"]
    existing.subject = row["subject"]
    existing.title = row["title"]
    existing.stem = row["stem"]
    existing.analysis = row["analysis"]
    existing.point_ids = row["point_ids"]
    existing.options = row["options"]
    existing.answer = row["answer"]
    existing.sub_questions = row["sub_questions"]
    db.add(existing)
    db.flush()

    related_changes = sync_related_question_identity(
        db,
        question_uid=existing.question_uid,
        year=existing.year,
        question_id=existing.question_id,
    )

    return existing, {
        "identityChanged": identity_changed,
        "oldPath": str(old_path.resolve()),
        "newPath": str(new_path.resolve()),
        "markdownMoved": identity_changed and old_path.resolve() != new_path.resolve(),
        "relatedChanges": related_changes,
        "markdown": markdown,
    }


def serialize_question_row(row: dict) -> dict:
    return {
        "questionUid": row.get("question_uid") or row.get("questionUid") or "",
        "year": row["year"],
        "questionId": row["question_id"],
        "type": row["type"],
        "subject": row["subject"],
        "title": row["title"],
        "stem": row["stem"],
        "analysis": row["analysis"],
        "pointIds": row["point_ids"],
        "options": row["options"],
        "answer": row["answer"],
        "subQuestions": row["sub_questions"],
    }
