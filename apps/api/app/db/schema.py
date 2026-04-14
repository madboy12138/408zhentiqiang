from __future__ import annotations

import logging
from pathlib import Path
from threading import Lock

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory

from app.core.config import settings
from app.db.runtime import database_url, engine, is_sqlite


logger = logging.getLogger(__name__)

backend_root = Path(__file__).resolve().parents[2]
alembic_ini_path = backend_root / "alembic.ini"
alembic_script_path = backend_root / "alembic"
schema_lock = Lock()


def _build_alembic_config() -> Config:
    config = Config(str(alembic_ini_path))
    config.set_main_option("script_location", str(alembic_script_path))
    config.set_main_option("sqlalchemy.url", settings.database_url or database_url)
    return config


def _get_head_revision(config: Config) -> str | None:
    script = ScriptDirectory.from_config(config)
    heads = script.get_heads()
    if len(heads) > 1:
        raise RuntimeError("检测到多个 Alembic head，当前启动流程无法自动选择迁移分支。")
    return heads[0] if heads else None


def _get_current_revision() -> str | None:
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def ensure_dev_schema_up_to_date() -> bool:
    if settings.env != "dev" or is_sqlite:
        return False

    with schema_lock:
        config = _build_alembic_config()
        head_revision = _get_head_revision(config)
        if head_revision is None:
            return False

        current_revision = _get_current_revision()
        if current_revision == head_revision:
            return False

        logger.info(
            "Detected pending PostgreSQL migrations during dev startup: current=%s target=%s",
            current_revision or "<empty>",
            head_revision,
        )
        engine.dispose()
        command.upgrade(config, "head")
        engine.dispose()
        return True
