import unittest
from unittest.mock import patch

from alembic.config import Config

from app.db import schema


class DevSchemaBootstrapTestCase(unittest.TestCase):
    def test_skip_auto_upgrade_for_sqlite(self) -> None:
        with (
            patch.object(schema.settings, "env", "dev"),
            patch.object(schema, "is_sqlite", True),
            patch.object(schema.command, "upgrade") as upgrade_mock,
        ):
            changed = schema.ensure_dev_schema_up_to_date()

        self.assertFalse(changed)
        upgrade_mock.assert_not_called()

    def test_skip_auto_upgrade_when_revision_is_current(self) -> None:
        config = Config()

        with (
            patch.object(schema.settings, "env", "dev"),
            patch.object(schema, "is_sqlite", False),
            patch.object(schema, "_build_alembic_config", return_value=config),
            patch.object(schema, "_get_head_revision", return_value="0003_exam_code_layer"),
            patch.object(schema, "_get_current_revision", return_value="0003_exam_code_layer"),
            patch.object(schema.command, "upgrade") as upgrade_mock,
            patch.object(schema.engine, "dispose") as dispose_mock,
        ):
            changed = schema.ensure_dev_schema_up_to_date()

        self.assertFalse(changed)
        upgrade_mock.assert_not_called()
        dispose_mock.assert_not_called()

    def test_upgrade_to_head_when_revision_is_outdated(self) -> None:
        config = Config()

        with (
            patch.object(schema.settings, "env", "dev"),
            patch.object(schema, "is_sqlite", False),
            patch.object(schema, "_build_alembic_config", return_value=config),
            patch.object(schema, "_get_head_revision", return_value="0003_exam_code_layer"),
            patch.object(schema, "_get_current_revision", return_value="0002_subjective_ocr"),
            patch.object(schema.command, "upgrade") as upgrade_mock,
            patch.object(schema.engine, "dispose") as dispose_mock,
        ):
            changed = schema.ensure_dev_schema_up_to_date()

        self.assertTrue(changed)
        upgrade_mock.assert_called_once_with(config, "head")
        self.assertEqual(dispose_mock.call_count, 2)


if __name__ == "__main__":
    unittest.main()
