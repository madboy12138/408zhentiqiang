from __future__ import annotations

from fastapi import APIRouter

from app.scheduler.runtime import get_scheduler_service


router = APIRouter()


@router.get("/scheduler/healthz")
async def scheduler_healthz() -> dict:
    return get_scheduler_service().health()
