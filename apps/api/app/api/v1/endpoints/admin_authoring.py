import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.adapters.image_uploads import (
    ALLOWED_IMAGE_EXTENSIONS,
    build_safe_segment,
    is_valid_image_payload,
    resolve_image_extension,
)
from app.api.error_mapping import to_http_exception
from app.api.deps import get_current_admin_user
from app.core.config import settings
from app.db.session import get_db
from app.services.authoring.question_workflow import (
    search_existing_questions_payload,
    load_existing_question_draft_payload,
    preview_question_draft_payload,
    publish_question_draft_payload,
    save_question_draft_payload,
)
from app.services.grading_rubric_generation import generate_grading_rubric
from app.services.scoring_metadata_service import list_exam_question_type_metadata
from app.services.service_errors import NotFoundError

router = APIRouter(dependencies=[Depends(get_current_admin_user)])
question_asset_root = Path(settings.question_asset_root).resolve()
ALLOWED_QUESTION_IMAGE_EXTENSIONS = ALLOWED_IMAGE_EXTENSIONS


class StrictPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QuestionOptionInput(StrictPayload):
    key: str = Field(default="")
    text: str = Field(default="")


class QuestionSubQuestionInput(StrictPayload):
    id: int | None = None
    stem: str = Field(default="")
    answer: str = Field(default="")


class QuestionDraftInput(StrictPayload):
    questionUid: str = Field(default="")
    examCode: str
    year: int
    questionId: int
    answerType: str
    questionType: str
    section: str
    score: int
    title: str
    pointIds: list[str] = Field(default_factory=list)
    options: list[QuestionOptionInput] = Field(default_factory=list)
    answer: str = Field(default="")
    stem: str = Field(default="")
    analysis: str = Field(default="")
    subQuestions: list[QuestionSubQuestionInput] = Field(default_factory=list)
    gradingRubric: dict = Field(default_factory=dict)
    gradingRubricDraft: dict = Field(default_factory=dict)
    overwrite: bool = True


class QuestionRubricGenerationInput(StrictPayload):
    examCode: str = Field(..., min_length=1)
    title: str = Field(default="")
    answerType: str = Field(default="structured_text")
    questionType: str = Field(default="comprehensive")
    section: str = Field(default="ds")
    score: int = Field(default=0)
    answer: str = Field(default="")
    stem: str = Field(default="")
    analysis: str = Field(default="")
    subQuestions: list[QuestionSubQuestionInput] = Field(default_factory=list)


def build_safe_asset_basename(filename: str) -> str:
    stem = Path(str(filename or "")).stem
    return build_safe_segment(stem, fallback="image", max_length=48)


def build_question_asset_dir(exam_code: str, year: int, question_id: int) -> Path:
    target = (question_asset_root / str(exam_code) / str(year) / str(question_id)).resolve()
    try:
        target.relative_to(question_asset_root)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="题图目录非法") from exc
    return target


def get_next_asset_alt_text(asset_dir: Path) -> str:
    existing_count = 0
    if asset_dir.exists():
        for item in asset_dir.iterdir():
            if item.is_file() and item.suffix.lower() in ALLOWED_QUESTION_IMAGE_EXTENSIONS:
                existing_count += 1
    return f"图{existing_count + 1}"


@router.post("/upload-image")
async def upload_question_image(
    exam_code: str = Form(..., alias="examCode"),
    year: int = Form(...),
    question_id: int = Form(..., alias="questionId"),
    file: UploadFile = File(...),
) -> dict:
    if not str(exam_code or "").strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="examCode 不能为空")
    if year <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="year 必须是正整数")
    if question_id <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="questionId 必须是正整数")

    extension = resolve_image_extension(file.content_type, file.filename)
    if not extension:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持 PNG、JPG、WebP、GIF 图片")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上传文件不能为空")
    if len(content) > settings.question_asset_upload_max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"题图不能超过 {settings.question_asset_upload_max_bytes // (1024 * 1024)}MB",
        )
    if not is_valid_image_payload(extension, content):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上传的文件不是有效图片")

    asset_dir = build_question_asset_dir(exam_code, year, question_id)
    asset_dir.mkdir(parents=True, exist_ok=True)

    alt_text = get_next_asset_alt_text(asset_dir)
    safe_basename = build_safe_asset_basename(str(file.filename or ""))
    filename = f"{safe_basename}-{secrets.token_hex(4)}{extension}"
    target = (asset_dir / filename).resolve()
    try:
        target.relative_to(question_asset_root)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="题图路径非法") from exc

    target.write_bytes(content)
    asset_url = f"/question-assets/{exam_code}/{year}/{question_id}/{filename}"
    markdown = f"![{alt_text}]({asset_url})"

    return {
        "message": "图片已上传，可直接插入到题干或解析。",
        "examCode": exam_code,
        "year": year,
        "questionId": question_id,
        "assetUrl": asset_url,
        "altText": alt_text,
        "markdown": markdown,
        "savedPath": str(target),
    }


@router.get("/search")
def search_existing_questions(
    examCode: str = Query(..., min_length=1),
    year: int | None = Query(default=None, ge=2000, le=2100),
    questionId: int | None = Query(default=None, ge=1),
    section: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    limit: int = Query(default=120, ge=1, le=500),
    db: Session = Depends(get_db),
    ) -> dict:
    return search_existing_questions_payload(
        db,
        exam_code=examCode,
        year=year,
        question_id=questionId,
        section=section,
        keyword=keyword,
        limit=limit,
    )


@router.post("/preview")
def preview_question_draft(payload: QuestionDraftInput) -> dict:
    try:
        return preview_question_draft_payload(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/save-markdown")
def save_question_draft(payload: QuestionDraftInput, db: Session = Depends(get_db)) -> dict:
    try:
        return save_question_draft_payload(db, payload.model_dump(), overwrite=payload.overwrite)
    except NotFoundError as exc:
        raise to_http_exception(exc) from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/publish")
def publish_question_draft(payload: QuestionDraftInput, db: Session = Depends(get_db)) -> dict:
    try:
        return publish_question_draft_payload(db, payload.model_dump(), overwrite=payload.overwrite)
    except FileExistsError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except Exception:
        db.rollback()
        raise


@router.post("/generate-grading-rubric")
def generate_question_grading_rubric(payload: QuestionRubricGenerationInput) -> dict:
    if str(payload.answerType or "").strip() not in {"text", "structured_text"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="只有主观题支持生成评分依据。")

    try:
        sub_questions, grading_rubric_draft, review_warnings, debug = generate_grading_rubric(
            exam_code=payload.examCode,
            section=payload.section,
            question_type=payload.questionType,
            title=payload.title,
            stem=payload.stem,
            answer=payload.answer,
            analysis=payload.analysis,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    if not sub_questions or not grading_rubric_draft.get("subQuestions"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="未识别出可用小问，请补充题干或参考答案后重试。",
        )

    return {
        "message": "评分依据草稿已生成，请人工检查后再保存或发布。",
        "subQuestions": sub_questions,
        "gradingRubricDraft": grading_rubric_draft,
        "reviewWarnings": review_warnings,
        "debug": debug,
    }


@router.get("/metadata")
def get_authoring_metadata(
    examCode: str = Query(..., min_length=1),
    section: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    try:
        items = list_exam_question_type_metadata(db, exam_code=examCode, section_code=section)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return {
        "examCode": examCode,
        "sectionCode": section or "",
        "items": items,
    }


@router.get("/{questionUid}")
def load_existing_question_draft(questionUid: str, db: Session = Depends(get_db)) -> dict:
    try:
        return load_existing_question_draft_payload(db, question_uid=questionUid)
    except NotFoundError as exc:
        raise to_http_exception(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
