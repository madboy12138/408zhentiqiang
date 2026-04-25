import asyncio
from functools import lru_cache

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import APIRouter

from app.core.config import AGENT_ROOT
from app.core.feature_flags import agent_runtime_v2_enabled

router = APIRouter()


@lru_cache(maxsize=1)
def _current_alembic_head() -> str:
    config = Config(str(AGENT_ROOT / "alembic.ini"))
    script = ScriptDirectory.from_config(config)
    return str(script.get_current_head() or "")


@router.get("/healthz")
async def healthz() -> dict:
    loop = asyncio.get_running_loop()
    executor = getattr(loop, "_default_executor", None)
    executor_state = "uninitialized"
    queue_size = None
    active_threads = None
    if executor is not None:
        executor_state = "initialized"
        work_queue = getattr(executor, "_work_queue", None)
        threads = getattr(executor, "_threads", [])
        if work_queue is not None and hasattr(work_queue, "qsize"):
            queue_size = int(work_queue.qsize())
        active_threads = len([thread for thread in threads if thread.is_alive()])
    return {
        "status": "ok",
        "service": "kaoyan-agent",
        "alembic": _current_alembic_head(),
        "executor": executor_state,
        "executor_queue_size": queue_size,
        "executor_active_threads": active_threads,
        "agent_runtime_v2_enabled": agent_runtime_v2_enabled(),
    }
