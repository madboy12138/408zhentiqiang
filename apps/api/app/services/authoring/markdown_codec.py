from __future__ import annotations

import re
from pathlib import Path

import yaml

from app.core.config import settings
from app.core.exam_fields import answer_type_uses_option_selection


SECTION_ALIAS = {
    "题干": "stem",
    "stem": "stem",
    "解析": "analysis",
    "analysis": "analysis",
}
DEFAULT_QUESTION_SOURCE_ROOT = Path(settings.question_content_root).resolve()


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
        sections[title] = content[start:end].strip()

    return {
        "stem": sections.get("stem", ""),
        "analysis": sections.get("analysis", ""),
    }


def build_question_markdown(row: dict) -> str:
    front_matter = {
        "examCode": row["exam_code"],
        "year": row["year"],
        "questionId": row["question_id"],
        "answerType": row["answer_type"],
        "questionType": row["question_type"],
        "scorerKey": row.get("scorer_key") or "",
        "rubricTemplateKey": row.get("rubric_template_key") or "",
        "rubricVersion": row.get("rubric_template_version") or "",
        "resultViewKey": row.get("result_view_key") or "",
        "section": row["section"],
        "score": row["score"],
        "title": row["title"],
        "pointIds": row["point_ids"],
    }

    if answer_type_uses_option_selection(row["answer_type"]):
        front_matter["options"] = row["options"]
        front_matter["answer"] = row["answer"]
    else:
        if row["answer"]:
            front_matter["answer"] = row["answer"]
        if row["sub_questions"]:
            front_matter["subQuestions"] = row["sub_questions"]
        if row["grading_rubric"]:
            front_matter["gradingRubric"] = row["grading_rubric"]
        if row.get("grading_rubric_draft"):
            front_matter["gradingRubricDraft"] = row["grading_rubric_draft"]

    yaml_text = yaml.safe_dump(
        front_matter,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    ).strip()

    body_parts = [
        f"---\n{yaml_text}\n---",
        "## 题干",
        row["stem"].strip(),
        "## 解析",
        row["analysis"].strip(),
    ]
    return "\n\n".join(body_parts).strip() + "\n"


def save_question_markdown(
    row: dict,
    *,
    overwrite: bool = True,
    source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT,
) -> tuple[Path, str]:
    year_dir = source_root / row["exam_code"] / str(row["year"])
    year_dir.mkdir(parents=True, exist_ok=True)
    file_path = year_dir / f"{row['question_id']}.md"
    if file_path.exists() and not overwrite:
        raise FileExistsError(f"{file_path} 已存在，请开启“覆盖同名源文件”后重试")

    markdown = build_question_markdown(row)
    file_path.write_text(markdown, encoding="utf-8")
    return file_path, markdown


def get_question_source_path(
    exam_code: str,
    year: int,
    question_id: int,
    *,
    source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT,
) -> Path:
    return source_root / str(exam_code) / str(year) / f"{question_id}.md"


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
