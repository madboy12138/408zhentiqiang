from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.error_mapping import to_http_exception
from app.api.deps import get_current_admin_user
from app.db.session import get_db
from app.services.authoring.admin_questions import (
    get_admin_question_detail_payload,
    list_admin_questions_payload,
    update_admin_question_payload,
)
from app.services.service_errors import NotFoundError

router = APIRouter(dependencies=[Depends(get_current_admin_user)])


class QuestionOptionInput(BaseModel):
    key: str = Field(default="")
    text: str = Field(default="")


class QuestionSubQuestionInput(BaseModel):
    id: int | None = None
    stem: str = Field(default="")
    answer: str = Field(default="")


class QuestionUpdateInput(BaseModel):
    year: int
    questionId: int
    type: str
    subject: str
    title: str
    pointIds: list[str] = Field(default_factory=list)
    options: list[QuestionOptionInput] = Field(default_factory=list)
    answer: str = Field(default="")
    stem: str = Field(default="")
    analysis: str = Field(default="")
    subQuestions: list[QuestionSubQuestionInput] = Field(default_factory=list)
    gradingRubric: dict = Field(default_factory=dict)
    gradingRubricDraft: dict = Field(default_factory=dict)

@router.get("")
def list_admin_questions(
    year: int | None = Query(default=None, ge=2000, le=2100),
    subject: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    limit: int = Query(default=120, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict:
    return list_admin_questions_payload(db, year=year, subject=subject, keyword=keyword, limit=limit)


@router.get("/{question_uid}")
def get_admin_question_detail(question_uid: str, db: Session = Depends(get_db)) -> dict:
    try:
        return get_admin_question_detail_payload(db, question_uid=question_uid)
    except NotFoundError as exc:
        raise to_http_exception(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.put("/{question_uid}")
def update_admin_question(
    question_uid: str,
    payload: QuestionUpdateInput,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return update_admin_question_payload(db, question_uid=question_uid, payload=payload.model_dump())
    except FileExistsError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except Exception:
        db.rollback()
        raise
