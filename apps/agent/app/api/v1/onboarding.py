from __future__ import annotations

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.core.security import CurrentUser, get_current_user
from app.db.session import get_db
from app.models import PlanGeneration, StudyPlan, Thread
from app.services.plan_service import create_pending_plan_card, submit_plan_generation
from app.services.thread_events import emit_assistant_message


router = APIRouter()


@router.post("/onboarding/skip-to-plan")
def skip_to_plan(
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    user_id = current_user.user_id

    already_active = db.scalar(
        select(StudyPlan.id).where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True))).limit(1)
    )
    if already_active is not None:
        raise api_error(status.HTTP_409_CONFLICT, "plan_already_active", "用户已有激活计划")

    in_flight = db.scalar(
        select(PlanGeneration.id)
        .where(and_(PlanGeneration.user_id == user_id, PlanGeneration.status == "pending"))
        .limit(1)
    )
    if in_flight is not None:
        raise api_error(status.HTTP_503_SERVICE_UNAVAILABLE, "llm_unavailable", "计划正在生成中")

    home_thread = db.scalar(
        select(Thread).where(and_(Thread.user_id == user_id, Thread.kind == "home")).with_for_update()
    )
    if home_thread is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "home_thread_not_found", "未找到主页会话，请先打开首页")

    plan_card = create_pending_plan_card(db, user_id=user_id, diagnostic_test_id=None)
    emit_assistant_message(db, thread=home_thread, content=[plan_card])

    card_id = plan_card["card_id"]
    generation_id = plan_card["payload"]["generation_id"]

    db.commit()

    submit_plan_generation(
        user_id=user_id,
        card_id=card_id,
        generation_id=generation_id,
        diagnostic_test_id=None,
    )

    return JSONResponse(status_code=status.HTTP_200_OK, content={"plan_card": plan_card})
