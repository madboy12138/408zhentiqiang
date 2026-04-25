from __future__ import annotations

import importlib.util
import logging
import sys
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import ExamSession
from app.services.exam_duration import calculate_used_minutes


LOGGER = logging.getLogger(__name__)
AGENT_BRIDGE_MODULE_NAME = "_kaoyan_agent_mock_exam_bridge"


def _agent_bridge_path() -> Path:
    apps_dir = Path(__file__).resolve().parents[3]
    return apps_dir / "agent" / "app" / "services" / "mock_exam_bridge.py"


def _load_agent_bridge_module():
    existing = sys.modules.get(AGENT_BRIDGE_MODULE_NAME)
    if existing is not None:
        return existing

    bridge_path = _agent_bridge_path()
    spec = importlib.util.spec_from_file_location(AGENT_BRIDGE_MODULE_NAME, bridge_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load agent mock exam bridge from {bridge_path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[AGENT_BRIDGE_MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


def record_mock_exam_submission_from_api(db: Session, *, session: ExamSession) -> dict:
    if session.status != "submitted" or session.mode != "year_full":
        return {"matched": False, "reason": "unsupported_session"}

    try:
        bridge = _load_agent_bridge_module()
        used_minutes = calculate_used_minutes(
            session.started_at,
            session.submitted_at,
            int(session.duration_minutes or 0),
        )
        return bridge.record_mock_exam_submission(
            db,
            user_id=int(session.user_id),
            session_id=int(session.id),
            exam_code=str(session.exam_code or ""),
            year=int(session.year or 0),
            occurred_at=session.submitted_at,
            duration_ms=max(used_minutes, 0) * 60_000,
        )
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        LOGGER.exception("failed to record mock exam learning activity")
        return {"matched": False, "reason": "bridge_error"}
