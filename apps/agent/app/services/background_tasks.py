from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Awaitable, Callable


logger = logging.getLogger(__name__)


def submit(coro_factory: Callable[[], Awaitable[None]]) -> None:
    def _runner() -> None:
        try:
            asyncio.run(coro_factory())
        except Exception:
            logger.exception("background task failed")

    thread = threading.Thread(target=_runner, name="agent-background-task", daemon=True)
    thread.start()
