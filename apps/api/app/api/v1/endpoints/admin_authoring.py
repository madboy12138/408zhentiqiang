from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.error_mapping import to_http_exception
from app.api.deps import get_current_admin_user
from app.db.session import get_db
from app.services.authoring.question_assets import save_question_image_asset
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

@router.post("/upload-image")
async def upload_question_image(
    exam_code: str = Form(..., alias="examCode"),
    year: int = Form(...),
    question_id: int = Form(..., alias="questionId"),
    file: UploadFile = File(...),
) -> dict:
    content = await file.read()
    return save_question_image_asset(
        exam_code=exam_code,
        year=year,
        question_id=question_id,
        filename=str(file.filename or ""),
        content_type=str(file.content_type or ""),
        content=content,
    )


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
    if str(payload.questionType or "").strip() == "blank" or str(payload.answerType or "").strip() == "formula_text":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="填空题不支持 AI 生成评分依据。")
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
