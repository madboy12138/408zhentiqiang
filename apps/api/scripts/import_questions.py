from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from sqlalchemy import delete, inspect, select

backend_root = Path(__file__).resolve().parents[1]
if str(backend_root) not in sys.path:
    sys.path.insert(0, str(backend_root))

from app.core.config import settings  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import Question  # noqa: E402
from app.services.authoring.draft_transform import validate_and_transform_file  # noqa: E402


def collect_questions(source_root: Path) -> list[dict]:
    if not source_root.exists() or not source_root.is_dir():
        raise ValueError(f"题库目录不存在: {source_root}")

    all_rows: list[dict] = []
    dedupe_keys: set[tuple[str, int, int]] = set()

    exam_dirs = sorted([p for p in source_root.iterdir() if p.is_dir()], key=lambda p: p.name)

    for exam_dir in exam_dirs:
        expected_exam_code = str(exam_dir.name).strip()
        year_dirs = sorted(
            [p for p in exam_dir.iterdir() if p.is_dir() and re.fullmatch(r"\d{4}", p.name)],
            key=lambda p: p.name,
            reverse=True,
        )
        for year_dir in year_dirs:
            expected_year = int(year_dir.name)
            md_files = sorted([p for p in year_dir.glob("*.md") if p.is_file()], key=lambda p: p.name)
            for file_path in md_files:
                row = validate_and_transform_file(file_path, expected_year, expected_exam_code)
                key = (row["exam_code"], row["year"], row["question_id"])
                if key in dedupe_keys:
                    raise ValueError(
                        f"发现重复题号: exam={row['exam_code']} year={row['year']} id={row['question_id']} ({file_path})"
                    )
                dedupe_keys.add(key)
                all_rows.append(row)

    return all_rows


def ensure_schema_ready() -> None:
    if inspect(engine).has_table(Question.__tablename__):
        return

    raise RuntimeError("数据库 schema 尚未初始化，请先执行 `alembic upgrade head`。")


def import_questions(rows: list[dict], replace: bool = False) -> tuple[int, int]:
    ensure_schema_ready()
    inserted = 0
    updated = 0

    with SessionLocal() as db:
        if replace:
            db.execute(delete(Question))
            db.commit()

        for row in rows:
            stmt = select(Question).where(
                Question.exam_code == row["exam_code"],
                Question.year == row["year"],
                Question.question_id == row["question_id"],
            )
            existing = db.scalar(stmt)
            if existing:
                existing.exam_code = row["exam_code"]
                existing.answer_type = row["answer_type"]
                existing.question_type = row["question_type"]
                existing.section = row["section"]
                existing.score = row["score"]
                existing.title = row["title"]
                existing.stem = row["stem"]
                existing.analysis = row["analysis"]
                existing.point_ids = row["point_ids"]
                existing.options = row["options"]
                existing.answer = row["answer"]
                existing.sub_questions = row["sub_questions"]
                existing.grading_rubric = row["grading_rubric"]
                existing.grading_rubric_draft = row["grading_rubric_draft"]
                updated += 1
            else:
                db.add(Question(**row))
                inserted += 1

        db.commit()

    return inserted, updated


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="导入前端 Markdown 题库到后端数据库")
    default_source = Path(settings.question_content_root).resolve()
    parser.add_argument("--source", type=Path, default=default_source, help="题库根目录，默认 ../../content/questions")
    parser.add_argument("--replace", action="store_true", help="导入前清空 questions 表")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rows = collect_questions(args.source)
    inserted, updated = import_questions(rows, replace=args.replace)
    print(f"[import-questions] 完成，共 {len(rows)} 道题；新增 {inserted}，更新 {updated}。")


if __name__ == "__main__":
    main()
