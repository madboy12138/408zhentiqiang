from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, Callable
from zoneinfo import ZoneInfo

from redis.exceptions import RedisError
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import LearningActivity, StudyPlan, Thread, UserKnowledgeState, UserProfile
from app.orchestrator.graph import build_agent_graph
from app.state.redis_client import SessionStateError, get_session_state


LOGGER = logging.getLogger(__name__)


GraphFactory = Callable[[], Any]


@dataclass(frozen=True)
class ProactiveTrigger:
    user_id: int
    thread_id: str
    trigger_type: str
    trigger_reason: str
    input_text: str
    user_context: dict[str, Any] = field(default_factory=dict)
    event_payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ProactiveScanResult:
    scanned_users: int = 0
    triggered_users: int = 0
    skipped_users: int = 0
    errors: list[dict[str, Any]] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "scanned_users": self.scanned_users,
            "triggered_users": self.triggered_users,
            "skipped_users": self.skipped_users,
            "errors": self.errors,
            "details": self.details,
        }


class CooldownStore:
    def claim(self, *, user_id: int, trigger_type: str, ttl_seconds: int) -> bool:
        raise NotImplementedError


class RedisCooldownStore(CooldownStore):
    def claim(self, *, user_id: int, trigger_type: str, ttl_seconds: int) -> bool:
        try:
            state = get_session_state()
            key = f"{state.namespace}:proactive_cooldown:{trigger_type}:{int(user_id)}"
            return bool(state.redis.set(key, "1", ex=max(1, int(ttl_seconds)), nx=True))
        except (RedisError, SessionStateError):
            LOGGER.warning(
                "proactive_cooldown_unavailable user_id=%s trigger_type=%s",
                user_id,
                trigger_type,
                exc_info=True,
            )
            return False


def _scheduler_local_now(value: datetime | None = None) -> datetime:
    if value is not None:
        if value.tzinfo is None:
            return value.replace(tzinfo=ZoneInfo(str(settings.scheduler_timezone or "Asia/Shanghai")))
        return value.astimezone(ZoneInfo(str(settings.scheduler_timezone or "Asia/Shanghai")))
    return datetime.now(ZoneInfo(str(settings.scheduler_timezone or "Asia/Shanghai")))


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=ZoneInfo(str(settings.scheduler_timezone or "Asia/Shanghai")))
    return value.astimezone(UTC)


def _parse_date(value: Any) -> date | None:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


class ProactiveEngine:
    def __init__(
        self,
        *,
        session_factory: sessionmaker | None = None,
        graph_factory: GraphFactory | None = None,
        cooldown_store: CooldownStore | None = None,
    ) -> None:
        self.session_factory = session_factory or SessionLocal
        self.graph_factory = graph_factory or build_agent_graph
        self.cooldown_store = cooldown_store or RedisCooldownStore()

    def scan(self, *, now: datetime | None = None) -> ProactiveScanResult:
        local_now = _scheduler_local_now(now)
        now_utc = _utc(local_now)
        with self.session_factory() as db:
            users = self._home_users(db)

        scanned = len(users)
        triggered_user_ids: set[int] = set()
        skipped = 0
        errors: list[dict[str, Any]] = []
        details: dict[str, Any] = {"triggers": {}}

        for user_id, thread_id in users:
            try:
                with self.session_factory() as db:
                    triggers = self._detect_user_triggers(
                        db,
                        user_id=user_id,
                        thread_id=thread_id,
                        local_today=local_now.date(),
                        now_utc=now_utc,
                    )
                claimed = 0
                for trigger in triggers:
                    if not self.cooldown_store.claim(
                        user_id=user_id,
                        trigger_type=trigger.trigger_type,
                        ttl_seconds=int(settings.proactive_cooldown_seconds),
                    ):
                        continue
                    self._invoke_trigger(trigger)
                    claimed += 1
                    details["triggers"][trigger.trigger_type] = (
                        int(details["triggers"].get(trigger.trigger_type, 0)) + 1
                    )
                if claimed:
                    triggered_user_ids.add(user_id)
                else:
                    skipped += 1
            except Exception as exc:
                LOGGER.exception("proactive_scan_user_failed user_id=%s", user_id)
                errors.append({"user_id": user_id, "error": type(exc).__name__, "message": str(exc)})

        return ProactiveScanResult(
            scanned_users=scanned,
            triggered_users=len(triggered_user_ids),
            skipped_users=skipped,
            errors=errors,
            details=details,
        )

    @staticmethod
    def _home_users(db: Session) -> list[tuple[int, str]]:
        rows = db.execute(
            select(UserProfile.user_id, Thread.id)
            .join(Thread, and_(Thread.user_id == UserProfile.user_id, Thread.kind == "home"))
            .where(UserProfile.onboarding_status == "completed")
            .order_by(UserProfile.user_id.asc())
        ).all()
        return [(int(user_id), str(thread_id)) for user_id, thread_id in rows]

    def _detect_user_triggers(
        self,
        db: Session,
        *,
        user_id: int,
        thread_id: str,
        local_today: date,
        now_utc: datetime,
    ) -> list[ProactiveTrigger]:
        triggers: list[ProactiveTrigger] = []
        silence = self._long_silence_trigger(db, user_id=user_id, thread_id=thread_id, now_utc=now_utc)
        if silence is not None:
            triggers.append(silence)
        weak = self._weak_points_trigger(db, user_id=user_id, thread_id=thread_id)
        if weak is not None:
            triggers.append(weak)
        stage = self._stage_boundary_trigger(
            db,
            user_id=user_id,
            thread_id=thread_id,
            local_today=local_today,
        )
        if stage is not None:
            triggers.append(stage)
        return triggers

    def _long_silence_trigger(
        self,
        db: Session,
        *,
        user_id: int,
        thread_id: str,
        now_utc: datetime,
    ) -> ProactiveTrigger | None:
        last_activity = db.scalar(
            select(func.max(LearningActivity.occurred_at)).where(LearningActivity.user_id == user_id)
        )
        if last_activity is None:
            return None
        if last_activity.tzinfo is None:
            last_activity = last_activity.replace(tzinfo=UTC)
        silence_hours = int(settings.proactive_silence_hours or 24)
        if last_activity > now_utc - timedelta(hours=silence_hours):
            return None
        return ProactiveTrigger(
            user_id=user_id,
            thread_id=thread_id,
            trigger_type="long_silence",
            trigger_reason=f"{silence_hours}h_no_learning_activity",
            input_text=f"用户已经超过 {silence_hours} 小时没有学习记录，请给一个低压力的恢复建议。",
            user_context={
                "proactive": {
                    "trigger_type": "long_silence",
                    "last_activity_at": last_activity.isoformat(),
                    "silence_hours": silence_hours,
                }
            },
            event_payload={"last_activity_at": last_activity.isoformat(), "silence_hours": silence_hours},
        )

    def _weak_points_trigger(
        self,
        db: Session,
        *,
        user_id: int,
        thread_id: str,
    ) -> ProactiveTrigger | None:
        threshold = Decimal(str(settings.proactive_weak_point_threshold or 0.45))
        min_count = max(1, int(settings.proactive_weak_point_min_count or 3))
        rows = db.scalars(
            select(UserKnowledgeState)
            .where(
                and_(
                    UserKnowledgeState.user_id == user_id,
                    UserKnowledgeState.mastery_score <= threshold,
                )
            )
            .order_by(UserKnowledgeState.mastery_score.asc(), UserKnowledgeState.point_id.asc())
            .limit(min_count)
        ).all()
        if len(rows) < min_count:
            return None
        weak_points = [
            {"point_id": row.point_id, "mastery_score": float(row.mastery_score)}
            for row in rows
        ]
        return ProactiveTrigger(
            user_id=user_id,
            thread_id=thread_id,
            trigger_type="weak_point_accumulation",
            trigger_reason=f"{len(rows)}_points_below_{threshold}",
            input_text="用户薄弱知识点已经积累到需要处理，请建议一个短时间的复习动作。",
            user_context={"proactive": {"trigger_type": "weak_point_accumulation", "weak_points": weak_points}},
            event_payload={"weak_points": weak_points, "threshold": float(threshold)},
        )

    def _stage_boundary_trigger(
        self,
        db: Session,
        *,
        user_id: int,
        thread_id: str,
        local_today: date,
    ) -> ProactiveTrigger | None:
        plan = db.scalar(
            select(StudyPlan)
            .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
            .order_by(StudyPlan.generated_at.desc())
        )
        if plan is None or plan.valid_to < local_today:
            return None
        stage_from, stage_to = self._resolve_stage_transition(plan.generation_context_json, local_today)
        if stage_from is None:
            return None
        context = {
            "trigger_type": "plan_stage_boundary",
            "plan_id": str(plan.id),
            "stage_from": stage_from,
            "stage_to": stage_to,
        }
        return ProactiveTrigger(
            user_id=user_id,
            thread_id=thread_id,
            trigger_type="plan_stage_boundary",
            trigger_reason="stage_end_date_plus_one",
            input_text="用户的长期计划进入新阶段，请提醒他查看阶段变化，并用不强迫的语气给出下一步。",
            user_context={"proactive": context},
            event_payload=context,
        )

    @staticmethod
    def _resolve_stage_transition(context: Any, local_today: date) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        if not isinstance(context, dict):
            return None, None
        current_stage = context.get("current_stage")
        if isinstance(current_stage, dict):
            end_date = _parse_date(current_stage.get("end_date"))
            if end_date is not None and end_date + timedelta(days=1) == local_today:
                return current_stage, None

        stages = context.get("stages")
        if not isinstance(stages, list):
            return None, None
        for index, stage in enumerate(stages):
            if not isinstance(stage, dict):
                continue
            end_date = _parse_date(stage.get("end_date"))
            if end_date is not None and end_date + timedelta(days=1) == local_today:
                next_stage = stages[index + 1] if index + 1 < len(stages) and isinstance(stages[index + 1], dict) else None
                return stage, next_stage
        return None, None

    def _invoke_trigger(self, trigger: ProactiveTrigger) -> None:
        self.graph_factory().invoke(
            {
                "user_id": trigger.user_id,
                "thread_id": trigger.thread_id,
                "source": "proactive",
                "event_type": "proactive",
                "input_text": trigger.input_text,
                "event": {
                    "event_type": "proactive",
                    "trigger_type": trigger.trigger_type,
                    "trigger_reason": trigger.trigger_reason,
                    **trigger.event_payload,
                },
                "route": {"route_kind": "chat"},
                "user_context": trigger.user_context,
            }
        )
