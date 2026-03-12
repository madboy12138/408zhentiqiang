from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml
from sqlalchemy import delete, select

backend_root = Path(__file__).resolve().parents[1]
if str(backend_root) not in sys.path:
    sys.path.insert(0, str(backend_root))

from app.db.session import SessionLocal, init_db  # noqa: E402
from app.models import Question  # noqa: E402

SUBJECT_SET = {"ds", "co", "os", "cn"}
TYPE_SET = {"choice", "subjective"}
SECTION_ALIAS = {
    "题干": "stem",
    "stem": "stem",
    "解析": "analysis",
    "analysis": "analysis",
}


def normalize_line_endings(text: str = "") -> str:
    return str(text).replace("\r\n", "\n")


def parse_front_matter(raw_text: str, file_path: Path) -> tuple[dict, str]:
    normalized = normalize_line_endings(raw_text)
    if not normalized.startswith("---\n"):
        raise ValueError(f"{file_path} 缺少 front matter")

    end_index = normalized.find("\n---\n", 4)
    if end_index < 0:
        raise ValueError(f"{file_path} front matter 结束标记缺失")

    yaml_text = normalized[4:end_index]
    body = normalized[end_index + 5 :]
    data = yaml.safe_load(yaml_text) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{file_path} front matter 必须是对象")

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


def validate_and_transform(file_path: Path, expected_year: int) -> dict:
    raw_text = file_path.read_text(encoding="utf-8")
    data, markdown_body = parse_front_matter(raw_text, file_path)
    sections = parse_sections(markdown_body)

    question_id = int(data.get("id") or 0)
    year = int(data.get("year") or expected_year)
    question_type = str(data.get("type") or "").strip()
    subject = str(data.get("subject") or "").strip()
    title = str(data.get("title") or "").strip()
    point_ids = data.get("pointIds") or []

    if question_id <= 0:
        raise ValueError(f"{file_path} 缺少合法 id")
    if year <= 0:
        raise ValueError(f"{file_path} 缺少合法 year")
    if question_type not in TYPE_SET:
        raise ValueError(f"{file_path} type 必须是 choice/subjective")
    if subject not in SUBJECT_SET:
        raise ValueError(f"{file_path} subject 必须是 ds/co/os/cn")
    if not title:
        raise ValueError(f"{file_path} title 不能为空")
    if not isinstance(point_ids, list) or not point_ids:
        raise ValueError(f"{file_path} pointIds 不能为空")
    if not sections["stem"].strip():
        raise ValueError(f"{file_path} 必须包含 ## 题干")

    options: list = []
    answer = ""
    sub_questions: list = []

    if question_type == "choice":
        options = data.get("options")
        answer = str(data.get("answer") or "").strip()
        if not isinstance(options, list) or len(options) < 2:
            raise ValueError(f"{file_path} 选择题 options 至少 2 项")
        option_keys = {str(item.get("key") or "").strip() for item in options if isinstance(item, dict)}
        if answer not in option_keys:
            raise ValueError(f"{file_path} answer 必须命中 options.key")
    else:
        sub_questions = data.get("subQuestions")
        if sub_questions is None:
            sub_questions = []
        if not isinstance(sub_questions, list):
            raise ValueError(f"{file_path} subjective 题型的 subQuestions 必须是数组")

    return {
        "year": year,
        "question_id": question_id,
        "type": question_type,
        "subject": subject,
        "title": title,
        "stem": sections["stem"],
        "analysis": str(sections.get("analysis") or data.get("analysis") or "").strip(),
        "point_ids": point_ids,
        "options": options,
        "answer": answer,
        "sub_questions": sub_questions,
    }


def collect_questions(source_root: Path) -> list[dict]:
    if not source_root.exists() or not source_root.is_dir():
        raise ValueError(f"题库目录不存在: {source_root}")

    all_rows: list[dict] = []
    dedupe_keys: set[tuple[int, int]] = set()

    year_dirs = sorted(
        [p for p in source_root.iterdir() if p.is_dir() and re.fullmatch(r"\d{4}", p.name)],
        key=lambda p: p.name,
        reverse=True,
    )

    for year_dir in year_dirs:
        expected_year = int(year_dir.name)
        md_files = sorted([p for p in year_dir.glob("*.md") if p.is_file()], key=lambda p: p.name)
        for file_path in md_files:
            row = validate_and_transform(file_path, expected_year)
            key = (row["year"], row["question_id"])
            if key in dedupe_keys:
                raise ValueError(f"发现重复题号: year={row['year']} id={row['question_id']} ({file_path})")
            dedupe_keys.add(key)
            all_rows.append(row)

    return all_rows


def import_questions(rows: list[dict], replace: bool = False) -> tuple[int, int]:
    init_db()
    inserted = 0
    updated = 0

    with SessionLocal() as db:
        if replace:
            db.execute(delete(Question))
            db.commit()

        for row in rows:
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
                updated += 1
            else:
                db.add(Question(**row))
                inserted += 1

        db.commit()

    return inserted, updated


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="导入前端 Markdown 题库到后端数据库")
    default_source = backend_root.parent / "my-vue-app" / "content" / "questions"
    parser.add_argument("--source", type=Path, default=default_source, help="题库根目录，默认 ../my-vue-app/content/questions")
    parser.add_argument("--replace", action="store_true", help="导入前清空 questions 表")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rows = collect_questions(args.source)
    inserted, updated = import_questions(rows, replace=args.replace)
    print(f"[import-questions] 完成，共 {len(rows)} 道题；新增 {inserted}，更新 {updated}。")


if __name__ == "__main__":
    main()
