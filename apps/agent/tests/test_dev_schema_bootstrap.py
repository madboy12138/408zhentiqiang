from __future__ import annotations

from unittest.mock import patch

from alembic.config import Config

from app.db import schema


def test_skip_auto_upgrade_for_sqlite() -> None:
    with (
        patch.object(schema.settings, "env", "dev"),
        patch.object(schema, "is_sqlite", True),
        patch.object(schema.command, "upgrade") as upgrade_mock,
    ):
        changed = schema.ensure_dev_schema_up_to_date()

    assert changed is False
    upgrade_mock.assert_not_called()


def test_skip_auto_upgrade_outside_dev() -> None:
    with (
        patch.object(schema.settings, "env", "prod"),
        patch.object(schema, "is_sqlite", False),
        patch.object(schema.command, "upgrade") as upgrade_mock,
    ):
        changed = schema.ensure_dev_schema_up_to_date()

    assert changed is False
    upgrade_mock.assert_not_called()


def test_skip_auto_upgrade_when_revision_is_current() -> None:
    config = Config()

    with (
        patch.object(schema.settings, "env", "dev"),
        patch.object(schema, "is_sqlite", False),
        patch.object(schema, "_build_alembic_config", return_value=config),
        patch.object(schema, "_get_head_revision", return_value="0015_plan_adjustment_candidates"),
        patch.object(schema, "_get_current_revision", return_value="0015_plan_adjustment_candidates"),
        patch.object(schema.command, "upgrade") as upgrade_mock,
        patch.object(schema.engine, "dispose") as dispose_mock,
    ):
        changed = schema.ensure_dev_schema_up_to_date()

    assert changed is False
    upgrade_mock.assert_not_called()
    dispose_mock.assert_not_called()


def test_upgrade_to_head_when_revision_is_outdated() -> None:
    config = Config()

    with (
        patch.object(schema.settings, "env", "dev"),
        patch.object(schema, "is_sqlite", False),
        patch.object(schema, "_build_alembic_config", return_value=config),
        patch.object(schema, "_get_head_revision", return_value="0015_plan_adjustment_candidates"),
        patch.object(schema, "_get_current_revision", return_value="0012_mock_exam_plan_bridge"),
        patch.object(schema.command, "upgrade") as upgrade_mock,
        patch.object(schema.engine, "dispose") as dispose_mock,
    ):
        changed = schema.ensure_dev_schema_up_to_date()

    assert changed is True
    upgrade_mock.assert_called_once_with(config, "head")
    assert dispose_mock.call_count == 2
