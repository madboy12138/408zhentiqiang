from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Any, Callable
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.scheduler import jobs


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class JobRunSnapshot:
    job_id: str
    status: str
    started_at: str
    finished_at: str
    duration_ms: int
    result: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


def _enabled() -> bool:
    value = settings.scheduler_enabled
    if isinstance(value, str):
        return value.strip().lower() not in {"0", "false", "no", "off"}
    return bool(value)


class SchedulerService:
    def __init__(self) -> None:
        self._lock = Lock()
        self._scheduler: BackgroundScheduler | None = None
        self._last_runs: dict[str, JobRunSnapshot] = {}

    @property
    def timezone(self) -> str:
        return str(settings.scheduler_timezone or "Asia/Shanghai")

    def start(self) -> None:
        if not _enabled():
            return
        with self._lock:
            if self._scheduler is not None and self._scheduler.running:
                return
            timezone = ZoneInfo(self.timezone)
            scheduler = BackgroundScheduler(timezone=timezone)
            scheduler.add_job(
                self._recorded("daily_retrospective_2230", jobs.run_daily_retrospective_job),
                CronTrigger(hour=22, minute=30, timezone=timezone),
                id="daily_retrospective_2230",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
            scheduler.add_job(
                self._recorded("wrong_book_due_0000", jobs.run_wrong_book_due_job),
                CronTrigger(hour=0, minute=0, timezone=timezone),
                id="wrong_book_due_0000",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
            scheduler.add_job(
                self._recorded("plan_expiry_0010", jobs.run_plan_expiry_job),
                CronTrigger(hour=0, minute=10, timezone=timezone),
                id="plan_expiry_0010",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
            scheduler.add_job(
                self._recorded("weekly_autopilot_generate", jobs.weekly_autopilot_generate),
                CronTrigger(day_of_week="sun", hour=22, minute=0, timezone=timezone),
                id="weekly_autopilot_generate",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
            scheduler.add_job(
                self._recorded("async_retry_plan_generation", jobs.async_retry_plan_generation),
                IntervalTrigger(minutes=5, timezone=timezone),
                id="async_retry_plan_generation",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
            scheduler.add_job(
                self._recorded("proactive_scan", jobs.run_proactive_scan_job),
                IntervalTrigger(
                    seconds=max(30, int(settings.proactive_scan_interval_seconds or 300)),
                    timezone=timezone,
                ),
                id="proactive_scan",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
            scheduler.start()
            self._scheduler = scheduler

    def shutdown(self) -> None:
        with self._lock:
            scheduler = self._scheduler
            self._scheduler = None
        if scheduler is not None and scheduler.running:
            scheduler.shutdown(wait=False)

    def _recorded(self, job_id: str, fn: Callable[[], Any]) -> Callable[[], None]:
        def _run() -> None:
            started = datetime.now(UTC)
            timer = time.perf_counter()
            try:
                raw_result = fn()
                result = raw_result.to_dict() if hasattr(raw_result, "to_dict") else {"value": raw_result}
                snapshot = JobRunSnapshot(
                    job_id=job_id,
                    status="ok",
                    started_at=started.isoformat(),
                    finished_at=datetime.now(UTC).isoformat(),
                    duration_ms=int((time.perf_counter() - timer) * 1000),
                    result=result if isinstance(result, dict) else {"value": result},
                )
            except Exception as exc:
                LOGGER.exception("scheduler_job_failed job_id=%s", job_id)
                snapshot = JobRunSnapshot(
                    job_id=job_id,
                    status="error",
                    started_at=started.isoformat(),
                    finished_at=datetime.now(UTC).isoformat(),
                    duration_ms=int((time.perf_counter() - timer) * 1000),
                    error=f"{type(exc).__name__}: {exc}",
                )
            with self._lock:
                self._last_runs[job_id] = snapshot

        return _run

    def health(self) -> dict[str, Any]:
        scheduler = self._scheduler
        return {
            "enabled": _enabled(),
            "running": bool(scheduler and scheduler.running),
            "timezone": self.timezone,
            "jobs": self._job_snapshots(),
            "last_runs": {
                job_id: snapshot.__dict__.copy()
                for job_id, snapshot in sorted(self._last_runs.items())
            },
        }

    def _job_snapshots(self) -> list[dict[str, Any]]:
        scheduler = self._scheduler
        if scheduler is None:
            return []
        snapshots: list[dict[str, Any]] = []
        for job in scheduler.get_jobs():
            snapshots.append(
                {
                    "id": job.id,
                    "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                }
            )
        return snapshots


_SERVICE = SchedulerService()


def get_scheduler_service() -> SchedulerService:
    return _SERVICE
