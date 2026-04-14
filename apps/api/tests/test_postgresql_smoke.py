import os
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from sqlalchemy import create_engine, text


BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEST_POSTGRES_URL = os.getenv("TEST_POSTGRES_URL")


@unittest.skipUnless(TEST_POSTGRES_URL, "Set TEST_POSTGRES_URL to a disposable PostgreSQL database.")
class PostgreSQLSmokeTestCase(unittest.TestCase):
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

    def test_upgrade_import_and_api_smoke(self) -> None:
        self._reset_public_schema()
        self._run_backend_command("-m", "alembic", "-c", "alembic.ini", "upgrade", "head")
        self._run_backend_command("scripts/import_questions.py", "--replace")

        smoke_script = textwrap.dedent(
            """
            from fastapi.testclient import TestClient

            from app.core.config import settings
            from app.main import create_app

            with TestClient(create_app()) as client:
                years_response = client.get(f"{settings.api_v1_prefix}/questions/years")
                assert years_response.status_code == 200, years_response.text
                years = years_response.json()["years"]
                assert years, years_response.text
                year = years[0]

                list_response = client.get(
                    f"{settings.api_v1_prefix}/questions",
                    params={"year": year},
                )
                assert list_response.status_code == 200, list_response.text
                items = list_response.json()["items"]
                assert items, list_response.text

                first_item = items[0]
                detail_response = client.get(
                    f"{settings.api_v1_prefix}/questions/{first_item['questionId']}",
                    params={"year": year},
                )
                assert detail_response.status_code == 200, detail_response.text

                register_response = client.post(
                    f"{settings.api_v1_prefix}/auth/register",
                    json={
                        "account": "pg_smoke_user",
                        "password": "pgsmoke123456",
                        "name": "Postgres Smoke",
                    },
                )
                assert register_response.status_code == 200, register_response.text
                access_token = register_response.json()["accessToken"]
                headers = {"Authorization": f"Bearer {access_token}"}

                exam_response = client.post(
                    f"{settings.api_v1_prefix}/exams/sessions",
                    json={"mode": "year_full", "year": year},
                    headers=headers,
                )
                assert exam_response.status_code == 200, exam_response.text

                admin_login_response = client.post(
                    f"{settings.api_v1_prefix}/admin/auth/login",
                    json={"account": "admin", "password": "admin123456"},
                )
                assert admin_login_response.status_code == 200, admin_login_response.text
            """
        )

        self._run_backend_command("-c", smoke_script)

    def test_dev_startup_auto_upgrades_pending_migrations(self) -> None:
        self._reset_public_schema()
        self._run_backend_command("-m", "alembic", "-c", "alembic.ini", "upgrade", "0002_subjective_ocr")

        smoke_script = textwrap.dedent(
            """
            from fastapi.testclient import TestClient
            from sqlalchemy import create_engine, inspect, text

            from app.core.config import settings
            from app.db.runtime import database_url
            from app.main import create_app

            with TestClient(create_app()) as client:
                response = client.get(f"{settings.api_v1_prefix}/health")
                assert response.status_code == 200, response.text

            engine = create_engine(database_url)
            try:
                with engine.connect() as connection:
                    inspector = inspect(connection)
                    columns = {column["name"] for column in inspector.get_columns("exam_sessions")}
                    assert "exam_code" in columns, columns
                    revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
                    assert revision == "0003_exam_code_layer", revision
            finally:
                engine.dispose()
            """
        )

        self._run_backend_command("-c", smoke_script)


if __name__ == "__main__":
    unittest.main()
