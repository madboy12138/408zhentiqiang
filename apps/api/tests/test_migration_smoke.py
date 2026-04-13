import os
import subprocess
import sys
import unittest
from pathlib import Path

from sqlalchemy import create_engine, inspect, text


BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEST_POSTGRES_URL = os.getenv("TEST_POSTGRES_URL")


@unittest.skipUnless(TEST_POSTGRES_URL, "Set TEST_POSTGRES_URL to a disposable PostgreSQL database.")
class MigrationSmokeTestCase(unittest.TestCase):
    def _run_backend_command(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["DATABASE_URL"] = TEST_POSTGRES_URL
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

    def _reset_public_schema(self) -> None:
        engine = create_engine(TEST_POSTGRES_URL, isolation_level="AUTOCOMMIT")
        try:
            with engine.connect() as connection:
                connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
                connection.execute(text("CREATE SCHEMA public"))
        finally:
            engine.dispose()

    def test_alembic_upgrade_and_import_questions(self) -> None:
        self._reset_public_schema()
        self._run_backend_command("-m", "alembic", "-c", "alembic.ini", "upgrade", "head")

        engine = create_engine(TEST_POSTGRES_URL)
        try:
            inspector = inspect(engine)
            for table_name in ("users", "questions", "exam_sessions", "alembic_version"):
                self.assertTrue(inspector.has_table(table_name), table_name)

            answer_columns = {column["name"] for column in inspector.get_columns("exam_session_answers")}
            for column_name in (
                "subjective_answer_mode",
                "subjective_ocr_text",
                "subjective_ocr_status",
                "subjective_ocr_warnings",
                "subjective_ocr_error",
                "subjective_ocr_processed_at",
            ):
                self.assertIn(column_name, answer_columns)

            self._run_backend_command("scripts/import_questions.py", "--replace")

            with engine.begin() as conn:
                question_count = conn.execute(text("SELECT COUNT(*) FROM questions")).scalar_one()

            self.assertGreater(question_count, 0)
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
