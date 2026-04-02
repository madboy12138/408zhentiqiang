import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine, inspect, text


BACKEND_ROOT = Path(__file__).resolve().parents[1]


class MigrationSmokeTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="migration-smoke-")
        self.db_path = Path(self.temp_dir.name) / "migration-smoke.db"
        self.database_url = f"sqlite:///{self.db_path.as_posix()}"

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _run_backend_command(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["DATABASE_URL"] = self.database_url
        result = subprocess.run(
            [sys.executable, *args],
            cwd=BACKEND_ROOT,
            env=env,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            self.fail(
                "Command failed:\n"
                f"{' '.join(args)}\n"
                f"stdout:\n{result.stdout}\n"
                f"stderr:\n{result.stderr}"
            )
        return result

    def test_alembic_upgrade_and_import_questions(self) -> None:
        self._run_backend_command("-m", "alembic", "-c", "alembic.ini", "upgrade", "head")

        engine = create_engine(self.database_url)
        try:
            inspector = inspect(engine)
            for table_name in ("users", "questions", "exam_sessions", "alembic_version"):
                self.assertTrue(inspector.has_table(table_name), table_name)

            self._run_backend_command("scripts/import_questions.py", "--replace")

            with engine.begin() as conn:
                question_count = conn.execute(text("SELECT COUNT(*) FROM questions")).scalar_one()

            self.assertGreater(question_count, 0)
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
