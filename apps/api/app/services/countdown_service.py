from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.exam_schedule import ExamSchedule
from app.models.user import User

# 阶段判定阈值（单位：天）。负数代表已过期状态。
PHASE_BASELINE_MIN_DAYS = 180
PHASE_STRENGTHEN_MIN_DAYS = 60
PHASE_SPRINT_MIN_DAYS = 30


@dataclass(frozen=True)
class CountdownPayload:
    exam_code: str
    exam_date: date
    days_remaining: int
    days_persisted: Optional[int]
    phase: str
    phase_label: str
    started_at: Optional[date]


def _resolve_phase(days_remaining: int) -> tuple[str, str]:
    if days_remaining < 0:
        return "passed", "已开考"
    if days_remaining == 0:
        return "today", "今日开考"
    if days_remaining < PHASE_SPRINT_MIN_DAYS:
        return "final", "决战在即"
    if days_remaining < PHASE_STRENGTHEN_MIN_DAYS:
        return "sprint", "最后冲刺"
    if days_remaining < PHASE_BASELINE_MIN_DAYS:
        return "strengthen", "强化冲刺"
    return "baseline", "基础夯实"


def _pick_schedule_for_today(
    db: Session,
    *,
    exam_code: str,
    today: date,
) -> Optional[ExamSchedule]:
    upcoming = db.scalar(
        select(ExamSchedule)
        .where(ExamSchedule.exam_code == exam_code, ExamSchedule.exam_date >= today)
        .order_by(ExamSchedule.exam_date.asc())
    )
    if upcoming is not None:
        return upcoming
    # 若所有排期都已过期，则回落到最近一届，展示 "passed" 态。
    return db.scalar(
        select(ExamSchedule)
        .where(ExamSchedule.exam_code == exam_code)
        .order_by(ExamSchedule.exam_date.desc())
    )


def _resolve_user_start_date(user: Optional[User]) -> Optional[date]:
    if user is None:
        return None
    created_at = getattr(user, "created_at", None)
    if isinstance(created_at, datetime):
        return created_at.astimezone(timezone.utc).date() if created_at.tzinfo else created_at.date()
    if isinstance(created_at, date):
        return created_at
    return None


def build_countdown_payload(
    db: Session,
    *,
    exam_code: str,
    user: Optional[User],
    today: Optional[date] = None,
) -> Optional[CountdownPayload]:
    normalized_code = str(exam_code or "").strip()
    if not normalized_code:
        return None

    resolved_today = today or date.today()
    schedule = _pick_schedule_for_today(db, exam_code=normalized_code, today=resolved_today)
    if schedule is None:
        return None

    days_remaining = (schedule.exam_date - resolved_today).days
    phase, phase_label = _resolve_phase(days_remaining)

    started_at = _resolve_user_start_date(user)
    days_persisted: Optional[int] = None
    if started_at is not None:
        delta = (resolved_today - started_at).days
        days_persisted = max(delta, 0)

    return CountdownPayload(
        exam_code=normalized_code,
        exam_date=schedule.exam_date,
        days_remaining=days_remaining,
        days_persisted=days_persisted,
        phase=phase,
        phase_label=phase_label,
        started_at=started_at,
    )


def serialize_countdown(payload: CountdownPayload) -> dict:
    return {
        "examCode": payload.exam_code,
        "examDate": payload.exam_date.isoformat(),
        "daysRemaining": payload.days_remaining,
        "daysPersisted": payload.days_persisted,
        "phase": payload.phase,
        "phaseLabel": payload.phase_label,
        "startedAt": payload.started_at.isoformat() if payload.started_at else None,
    }
