from __future__ import annotations

import argparse
import copy
import re
import shutil
import sys
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin, urlparse
from urllib.error import URLError
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup, NavigableString, Tag, XMLParsedAsHTMLWarning

backend_root = Path(__file__).resolve().parents[1]
if str(backend_root) not in sys.path:
    sys.path.insert(0, str(backend_root))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.core.config import settings
from app.services.authoring.draft_transform import validate_and_transform_file
from app.services.authoring.markdown_codec import save_question_markdown
from csgraduates_408_overrides import QUESTION_OVERRIDES, TAG_POINT_MAP

DEFAULT_CONTENT_ROOT = Path(settings.question_content_root).resolve()
DEFAULT_ASSET_ROOT = Path(settings.question_asset_root).resolve()
BASE_URL_TEMPLATE = "https://www.csgraduates.com/study_methods/408quiz/{year}/"
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0 Safari/537.36"
    )
}
SKIP_TAGS = {"script", "style", "link"}

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)


def read_url_bytes(source_url: str, timeout: int = 60) -> bytes:
    candidates = [source_url]
    parsed = urlparse(source_url)
    if parsed.scheme == "https":
        candidates.append(parsed._replace(scheme="http").geturl())

    last_error: Exception | None = None
    for url in candidates:
        try:
            request = Request(url, headers=REQUEST_HEADERS)
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except URLError as exc:
            last_error = exc

    if last_error is not None:
        raise last_error
    raise ValueError(f"无法访问 URL: {source_url}")


def normalize_inline_text(text: str) -> str:
    value = str(text or "")
    value = value.replace("\xa0", " ")
    value = value.replace("\u200b", "")
    value = value.replace("\u2009", " ")
    value = value.replace("\u202f", " ")
    value = value.replace("\ufeff", "")
    value = re.sub(r"\s+", " ", value)
    return value


def normalize_markdown(text: str) -> str:
    value = str(text or "")
    value = value.replace("\r\n", "\n")
    value = re.sub(r"[ \t]+\n", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def subject_for_question(question_id: int) -> str:
    if question_id <= 11:
        return "ds"
    if question_id <= 22:
        return "co"
    if question_id <= 32:
        return "os"
    if question_id <= 40:
        return "cn"
    if question_id <= 42:
        return "ds"
    if question_id <= 44:
        return "co"
    if question_id <= 46:
        return "os"
    return "cn"


def truncate_title(stem: str, limit: int = 18) -> str:
    text = normalize_inline_text(stem)
    text = re.sub(r"\s+", " ", text).strip(" 。；;，,")
    return text[:limit] if len(text) <= limit else f"{text[:limit].rstrip()}..."


def dedupe_strings(values: Iterable[str]) -> list[str]:
    items: list[str] = []
    seen: set[str] = set()
    for raw in values:
        item = str(raw or "").strip()
        if not item or item in seen:
            continue
        items.append(item)
        seen.add(item)
    return items


def guess_point_ids(tags: list[str], stem: str) -> list[str]:
    points: list[str] = []
    combined = " ".join([*tags, stem])
    for tag in tags:
        points.extend(TAG_POINT_MAP.get(tag, []))
    if not points:
        for keyword, mapped in TAG_POINT_MAP.items():
            if keyword and keyword in combined:
                points.extend(mapped)
    return dedupe_strings(points)


def title_from_tags(tags: list[str], stem: str) -> str:
    if tags:
        if len(tags) == 1:
            return tags[0]
        return " / ".join(tags[:3])
    return truncate_title(stem)


@dataclass
class AssetStore:
    year: int
    question_id: int
    asset_root: Path
    counters: dict[str, int] = field(default_factory=dict)

    @property
    def question_dir(self) -> Path:
        return self.asset_root / str(self.year) / str(self.question_id)

    def reset(self) -> None:
        if self.question_dir.exists():
            shutil.rmtree(self.question_dir)

    def _next_name(self, section: str, suffix: str) -> tuple[Path, str]:
        index = self.counters.get(section, 0) + 1
        self.counters[section] = index
        self.question_dir.mkdir(parents=True, exist_ok=True)
        file_name = f"{section}_{index}.{suffix}"
        path = self.question_dir / file_name
        public_path = f"/question-assets/{self.year}/{self.question_id}/{file_name}"
        return path, public_path

    def save_svg(self, svg_tag: Tag, section: str) -> str:
        svg = copy.copy(svg_tag)
        if not svg.get("xmlns"):
            svg["xmlns"] = "http://www.w3.org/2000/svg"
        sanitize_svg_for_img(svg)
        path, public_path = self._next_name(section, "svg")
        path.write_text(str(svg), encoding="utf-8")
        return public_path

    def save_remote_image(self, source_url: str, section: str) -> str:
        parsed = urlparse(source_url)
        suffix = Path(parsed.path).suffix.lower().lstrip(".") or "png"
        path, public_path = self._next_name(section, suffix)
        payload = read_url_bytes(source_url, timeout=60)
        if suffix == "svg":
            text = payload.decode("utf-8", errors="ignore")
            soup = BeautifulSoup(text, "html.parser")
            svg = soup.find("svg")
            if svg is not None:
                if not svg.get("xmlns"):
                    svg["xmlns"] = "http://www.w3.org/2000/svg"
                sanitize_svg_for_img(svg)
                path.write_text(str(svg), encoding="utf-8")
                return public_path
        path.write_bytes(payload)
        return public_path


@dataclass
class RenderContext:
    year: int
    question_id: int
    base_url: str
    assets: AssetStore
    section: str

    def branch(self, section: str) -> "RenderContext":
        return RenderContext(
            year=self.year,
            question_id=self.question_id,
            base_url=self.base_url,
            assets=self.assets,
            section=section,
        )


def inline_text(node, ctx: RenderContext) -> str:
    if isinstance(node, NavigableString):
        return normalize_inline_text(str(node))

    if not isinstance(node, Tag):
        return ""

    name = node.name.lower()
    if name in SKIP_TAGS:
        return ""
    if name == "br":
        return "\n"
    if name in {"strong", "b"}:
        text = inline_children(node.children, ctx).strip()
        return f"**{text}**" if text else ""
    if name in {"em", "i"}:
        text = inline_children(node.children, ctx).strip()
        return f"*{text}*" if text else ""
    if name == "code":
        text = node.get_text("", strip=False).strip()
        return f"`{text}`" if text else ""
    if name == "a":
        return inline_children(node.children, ctx)
    if name == "sup":
        return f"^{inline_children(node.children, ctx).strip()}"
    if name == "sub":
        return f"_{inline_children(node.children, ctx).strip()}"
    if name == "img":
        source = str(node.get("src") or "").strip()
        if not source:
            return ""
        asset_url = ctx.assets.save_remote_image(urljoin(ctx.base_url, source), ctx.section)
        return f"![题图]({asset_url})"
    if name == "svg":
        asset_url = ctx.assets.save_svg(node, ctx.section)
        return f"![题图]({asset_url})"
    return inline_children(node.children, ctx)


def inline_children(children, ctx: RenderContext) -> str:
    text = "".join(inline_text(child, ctx) for child in children)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r" {2,}", " ", text)
    return text.strip()


def table_to_markdown(table: Tag, ctx: RenderContext) -> str:
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = tr.find_all(["th", "td"], recursive=False)
        if not cells:
            continue
        row = [inline_children(cell.children, ctx).replace("\n", "<br>") for cell in cells]
        rows.append(row)

    if not rows:
        return ""

    width = max(len(row) for row in rows)
    padded = [row + [""] * (width - len(row)) for row in rows]
    header = padded[0]
    body = padded[1:]

    def clean_cell(value: str) -> str:
        return str(value or "").replace("|", r"\|").strip()

    lines = [
        "| " + " | ".join(clean_cell(cell) for cell in header) + " |",
        "| " + " | ".join("---" for _ in range(width)) + " |",
    ]
    lines.extend("| " + " | ".join(clean_cell(cell) for cell in row) + " |" for row in body)
    return "\n".join(lines)


def list_to_markdown(node: Tag, ctx: RenderContext) -> str:
    lines: list[str] = []
    ordered = node.name.lower() == "ol"
    for index, item in enumerate(node.find_all("li", recursive=False), start=1):
        marker = f"{index}." if ordered else "-"
        blocks = render_blocks(item.children, ctx)
        if not blocks:
            continue
        first = blocks[0].replace("\n", " ").strip()
        lines.append(f"{marker} {first}")
        for block in blocks[1:]:
            lines.append(block)
    return "\n".join(lines)


def render_block(node, ctx: RenderContext) -> list[str]:
    if isinstance(node, NavigableString):
        text = normalize_inline_text(str(node)).strip()
        return [text] if text else []

    if not isinstance(node, Tag):
        return []

    name = node.name.lower()
    classes = set(node.get("class") or [])

    if name in SKIP_TAGS:
        return []
    if name == "table":
        markdown = table_to_markdown(node, ctx)
        return [markdown] if markdown else []
    if name in {"ul", "ol"}:
        markdown = list_to_markdown(node, ctx)
        return [markdown] if markdown else []
    if name == "pre":
        code = node.get_text("", strip=False).strip("\n")
        if not code:
            return []
        return [f"```\n{code}\n```"]
    if name == "img":
        source = str(node.get("src") or "").strip()
        if not source:
            return []
        asset_url = ctx.assets.save_remote_image(urljoin(ctx.base_url, source), ctx.section)
        return [f"![题图]({asset_url})"]
    if name == "svg":
        asset_url = ctx.assets.save_svg(node, ctx.section)
        return [f"![题图]({asset_url})"]
    if name == "div" and "svg-wrapper" in classes:
        svg = node.find("svg")
        if svg is not None:
            asset_url = ctx.assets.save_svg(svg, ctx.section)
            return [f"![题图]({asset_url})"]
        return []
    if name in {"p", "span"}:
        text = inline_children(node.children, ctx)
        return [text] if text else []
    if name == "div":
        if "choice-container" in classes or "answer-container" in classes or "feedback-area" in classes:
            return []
        return render_blocks(node.children, ctx)

    text = inline_children(node.children, ctx)
    return [text] if text else []


def render_blocks(nodes, ctx: RenderContext) -> list[str]:
    blocks: list[str] = []
    inline_buffer: list = []

    def flush_inline_buffer() -> None:
        nonlocal inline_buffer
        if not inline_buffer:
            return
        text = inline_children(inline_buffer, ctx)
        cleaned = normalize_markdown(text)
        if cleaned:
            blocks.append(cleaned)
        inline_buffer = []

    for node in nodes:
        if isinstance(node, NavigableString):
            if normalize_inline_text(str(node)).strip():
                inline_buffer.append(node)
            continue

        if not isinstance(node, Tag):
            continue

        name = node.name.lower()
        if name in {"a", "strong", "b", "em", "i", "code", "span", "sup", "sub", "br"}:
            inline_buffer.append(node)
            continue

        flush_inline_buffer()
        for block in render_block(node, ctx):
            cleaned = normalize_markdown(block)
            if cleaned:
                blocks.append(cleaned)

    flush_inline_buffer()
    compacted: list[str] = []
    for block in blocks:
        if compacted and compacted[-1] == block:
            continue
        compacted.append(block)
    return compacted


def sanitize_svg_for_img(svg: Tag) -> None:
    # Browsers often fail to render draw.io foreignObject text when the SVG is
    # loaded via <img>. Prefer the embedded image fallback that draw.io already
    # places inside each <switch>.
    for switch in list(svg.find_all("switch")):
        image = switch.find("image")
        if image is not None:
            switch.replace_with(copy.copy(image))
            continue
        switch.unwrap()

    for foreign in list(svg.find_all("foreignobject")):
        foreign.decompose()


def nodes_until_next_heading(heading: Tag) -> list:
    items: list = []
    node = heading
    while True:
        node = node.next_sibling
        if node is None:
            break
        if isinstance(node, Tag) and node.name == "h5":
            text = node.get_text(" ", strip=True)
            if text.isdigit():
                break
        items.append(node)
    return items


def extract_tags(container: Tag | None) -> list[str]:
    if container is None:
        return []
    box = container.find("div", class_="quiz-tag-container")
    if box is None:
        return []
    values = [item.get_text(" ", strip=True) for item in box.select(".quiz-tag")]
    if values:
        return dedupe_strings(values)
    return dedupe_strings(box.get_text("\n", strip=True).splitlines())


def explanation_to_markdown(explanation: Tag, ctx: RenderContext) -> str:
    cloned = BeautifulSoup(str(explanation), "html.parser")
    box = cloned.find(class_=explanation.get("class"))
    if box is None:
        return ""
    strong = box.find("strong")
    if strong is not None and "正确答案" in strong.get_text(" ", strip=True):
        strong.decompose()
    for br in list(box.find_all("br", recursive=False)):
        br.decompose()
    return "\n\n".join(render_blocks(box.children, ctx))


def options_from_container(container: Tag, ctx: RenderContext) -> list[dict]:
    options: list[dict] = []
    for label in container.select("form > label.choice-option, form > label.choice-option-inline"):
        input_node = label.find("input")
        key = str(input_node.get("value") or "").strip().upper() if input_node else ""
        text_node = label.find("span", class_="choice-text")
        text_blocks = render_blocks(text_node.children, ctx.branch(f"option_{key.lower() or 'x'}")) if text_node is not None else []
        text = "\n\n".join(text_blocks).strip()
        if not text and key:
            text = f"见图 {key}"
        if key and text:
            options.append({"key": key, "text": text})
    return options


def subjective_analysis(container: Tag | None, ctx: RenderContext) -> str:
    if container is None:
        return ""
    return "\n\n".join(render_blocks(container.children, ctx))


def apply_overrides(year: int, question_id: int, row: dict) -> dict:
    override = QUESTION_OVERRIDES.get(year, {}).get(question_id, {})
    if not override:
        return row
    patched = dict(row)
    for target_key, value in override.items():
        if target_key == "point_ids":
            patched["point_ids"] = list(value)
        elif target_key == "stem_replacements":
            for source, replacement in value:
                patched["stem"] = str(patched.get("stem") or "").replace(str(source), str(replacement))
        elif target_key == "analysis_replacements":
            for source, replacement in value:
                patched["analysis"] = str(patched.get("analysis") or "").replace(str(source), str(replacement))
        else:
            patched[target_key] = value
    return patched


def fetch_year_article(year: int) -> tuple[str, BeautifulSoup]:
    page_url = BASE_URL_TEMPLATE.format(year=year)
    html = read_url_bytes(page_url, timeout=60)
    soup = BeautifulSoup(html, "html.parser")
    content = soup.find("article") or soup.select_one(".td-content") or soup.find("main")
    if content is None:
        raise ValueError(f"{year} 页面未找到正文内容区")
    return page_url, content


def build_row(year: int, question_id: int, nodes: list, page_url: str, asset_root: Path) -> dict:
    asset_store = AssetStore(year=year, question_id=question_id, asset_root=asset_root)
    asset_store.reset()
    stem_ctx = RenderContext(year=year, question_id=question_id, base_url=page_url, assets=asset_store, section="stem")
    analysis_ctx = stem_ctx.branch("analysis")

    stem_nodes: list = []
    choice_box: Tag | None = None
    answer_box: Tag | None = None
    solution_box: Tag | None = None

    for node in nodes:
        if not isinstance(node, Tag):
            stem_nodes.append(node)
            continue
        classes = set(node.get("class") or [])
        if node.name == "div" and "choice-container" in classes:
            choice_box = node
            continue
        if node.name == "div" and "answer-container" in classes:
            answer_box = node
            continue
        if node.name == "div" and "solution-detail" in classes:
            solution_box = node
            continue
        if choice_box is None and answer_box is None:
            stem_nodes.append(node)

    stem = "\n\n".join(render_blocks(stem_nodes, stem_ctx))
    is_choice = question_id <= 40

    if is_choice:
        if choice_box is None:
            raise ValueError(f"{year}-{question_id} 未找到选择题容器")
        options = options_from_container(choice_box, stem_ctx)
        answer = str(choice_box.get("data-answer") or "").strip().upper()
        explanation = choice_box.find("div", class_="explanation")
        analysis = explanation_to_markdown(explanation, analysis_ctx) if explanation else ""
        tags = extract_tags(choice_box)
    else:
        if answer_box is None:
            raise ValueError(f"{year}-{question_id} 未找到主观题容器")
        options = []
        answer = ""
        analysis = subjective_analysis(solution_box, analysis_ctx)
        tags = extract_tags(answer_box)

    row = {
        "year": year,
        "question_id": question_id,
        "type": "choice" if is_choice else "subjective",
        "subject": subject_for_question(question_id),
        "title": title_from_tags(tags, stem),
        "stem": normalize_markdown(stem),
        "analysis": normalize_markdown(analysis),
        "point_ids": guess_point_ids(tags, stem),
        "options": options,
        "answer": answer,
        "sub_questions": [],
    }
    row = apply_overrides(year, question_id, row)
    if not row.get("point_ids"):
        raise ValueError(f"{year}-{question_id} 缺少 point_ids，请补充 overrides")
    return row


def generate_year(year: int, *, overwrite: bool, content_root: Path, asset_root: Path) -> list[Path]:
    page_url, article = fetch_year_article(year)
    outputs: list[Path] = []

    headings = [tag for tag in article.find_all("h5") if tag.get_text(" ", strip=True).isdigit()]
    if len(headings) != 47:
        raise ValueError(f"{year} 页面题目数异常，预期 47，实际 {len(headings)}")

    for heading in headings:
        question_id = int(heading.get_text(" ", strip=True))
        nodes = nodes_until_next_heading(heading)
        row = build_row(year, question_id, nodes, page_url, asset_root)
        file_path, _ = save_question_markdown(row, overwrite=overwrite, source_root=content_root)
        validate_and_transform_file(file_path, expected_year=year)
        outputs.append(file_path)

    return outputs


def import_into_database(replace: bool) -> None:
    from import_questions import collect_questions, import_questions

    rows = collect_questions(DEFAULT_CONTENT_ROOT)
    inserted, updated = import_questions(rows, replace=replace)
    print(f"[scrape-408] 数据库导入完成：共 {len(rows)} 道；新增 {inserted}，更新 {updated}。")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="抓取 csgraduates 408 真题页面并生成项目题库 Markdown")
    parser.add_argument("--year", type=int, required=True, help="目标年份，例如 2009")
    parser.add_argument("--overwrite", action="store_true", help="允许覆盖现有题目 Markdown")
    parser.add_argument("--content-root", type=Path, default=DEFAULT_CONTENT_ROOT, help="题库 Markdown 根目录")
    parser.add_argument("--asset-root", type=Path, default=DEFAULT_ASSET_ROOT, help="题图资源根目录")
    parser.add_argument("--import-db", action="store_true", help="生成后自动导入数据库")
    parser.add_argument("--replace-db", action="store_true", help="导入数据库前清空 questions 表")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    files = generate_year(
        args.year,
        overwrite=args.overwrite,
        content_root=args.content_root,
        asset_root=args.asset_root,
    )
    print(f"[scrape-408] {args.year} 生成完成，共 {len(files)} 道题。")
    if args.import_db:
        import_into_database(replace=args.replace_db)


if __name__ == "__main__":
    main()
