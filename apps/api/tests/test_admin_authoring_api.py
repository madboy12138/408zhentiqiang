import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.models import Question, User
from app.services import question_authoring
from app.services.authoring import question_workflow


class AdminAuthoringApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="admin-authoring-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.temp_source_root = Path(tempfile.mkdtemp(prefix="admin-authoring-source-"))
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        Base.metadata.create_all(bind=self.engine)
        self._seed_admin_and_question()
        self._patch_question_source_root()
        self._seed_markdown_file()

        self.app = FastAPI()
        self.app.include_router(api_router, prefix=settings.api_v1_prefix)

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        self.app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        self.engine.dispose()
        self._restore_question_source_root()
        shutil.rmtree(self.temp_source_root, ignore_errors=True)
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def _patch_question_source_root(self) -> None:
        self._original_get_question_source_path = question_workflow.get_question_source_path
        self._original_build_question_target_path = question_workflow.build_question_target_path
        self._original_save_question_markdown = question_workflow.save_question_markdown

        def get_question_source_path(year: int, question_id: int):
            return self.temp_source_root / str(year) / f"{question_id}.md"

        def build_question_target_path(row: dict, source_root=None):
            return str((self.temp_source_root / str(row["year"]) / f'{row["question_id"]}.md').resolve())

        def save_question_markdown(row: dict, *, overwrite: bool = True):
            return question_authoring.save_question_markdown(
                row,
                overwrite=overwrite,
                source_root=self.temp_source_root,
            )

        question_workflow.get_question_source_path = get_question_source_path
        question_workflow.build_question_target_path = build_question_target_path
        question_workflow.save_question_markdown = save_question_markdown

    def _restore_question_source_root(self) -> None:
        question_workflow.get_question_source_path = self._original_get_question_source_path
        question_workflow.build_question_target_path = self._original_build_question_target_path
        question_workflow.save_question_markdown = self._original_save_question_markdown

    def _seed_admin_and_question(self) -> None:
        with self.SessionLocal() as db:
            db.add(
                User(
                    account="admin_authoring_user",
                    name="录题管理员",
                    password_hash=hash_password("admin123456"),
                    role="admin",
                )
            )
            db.add(
                Question(
                    question_uid="q_admin_authoring_1",
                    year=2025,
                    question_id=8,
                    type="choice",
                    subject="ds",
                    title="录题加载测试题",
                    stem="原始题干",
                    analysis="原始解析",
                    point_ids=["DS-1-1"],
                    options=[
                        {"key": "A", "text": "选项 A"},
                        {"key": "B", "text": "选项 B"},
                    ],
                    answer="A",
                    sub_questions=[],
                )
            )
            db.commit()

    def _seed_markdown_file(self) -> None:
        with self.SessionLocal() as db:
            question = db.scalar(select(Question).where(Question.question_uid == "q_admin_authoring_1"))
            row = question_authoring.build_question_row_from_model(question)
            question_authoring.save_question_markdown(row, source_root=self.temp_source_root)

    def _admin_headers(self) -> dict[str, str]:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/auth/login",
            json={"account": "admin_authoring_user", "password": "admin123456"},
        )
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def assert_not_contains_legacy_keys(self, payload: object, *keys: str) -> None:
        encoded = json.dumps(payload, ensure_ascii=False)
        for key in keys:
            self.assertNotIn(f'"{key}"', encoded)

    def _build_payload(self, **overrides) -> dict:
        payload = {
            "questionUid": "q_admin_authoring_1",
            "year": 2025,
            "questionId": 8,
            "type": "choice",
            "subject": "ds",
            "title": "录题加载测试题",
            "pointIds": ["DS-1-1"],
            "options": [
                {"key": "A", "text": "选项 A"},
                {"key": "B", "text": "选项 B"},
            ],
            "answer": "A",
            "stem": "原始题干",
            "analysis": "原始解析",
            "subQuestions": [],
            "gradingRubric": {},
            "gradingRubricDraft": {},
            "overwrite": True,
        }
        payload.update(overrides)
        return payload

    def test_search_existing_questions_returns_question_uid_items(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/search",
            params={"year": 2025, "subject": "ds"},
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["total"], 1)
        self.assertEqual(payload["items"][0]["questionUid"], "q_admin_authoring_1")
        self.assertEqual(payload["items"][0]["relationSummary"], {
            "commentCount": 0,
            "tagCount": 0,
            "wrongBookCount": 0,
            "submissionCount": 0,
        })

    def test_search_existing_questions_supports_question_id_filter(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/search",
            params={"questionId": 8},
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["filters"]["questionId"], 8)
        self.assertEqual(payload["total"], 1)
        self.assertEqual(payload["items"][0]["questionUid"], "q_admin_authoring_1")

        empty_response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/search",
            params={"questionId": 99},
            headers=self._admin_headers(),
        )
        self.assertEqual(empty_response.status_code, 200)
        self.assertEqual(empty_response.json()["total"], 0)

    def test_load_existing_question_draft_uses_question_uid_contract(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/q_admin_authoring_1",
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assert_not_contains_legacy_keys(
            payload,
            "question_uid",
            "question_id",
            "point_ids",
            "sub_questions",
            "grading_rubric",
            "grading_rubric_draft",
        )
        self.assertEqual(payload["question"]["questionUid"], "q_admin_authoring_1")
        self.assertEqual(payload["question"]["questionId"], 8)
        self.assertEqual(payload["relationSummary"], {
            "commentCount": 0,
            "tagCount": 0,
            "wrongBookCount": 0,
            "submissionCount": 0,
        })

    def test_legacy_load_endpoint_is_no_longer_available(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/load",
            params={"year": 2025, "questionId": 8},
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 404)

    def test_save_markdown_keeps_question_uid_for_existing_question(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/save-markdown",
            json=self._build_payload(title="录题加载测试题 - 草稿更新"),
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["question"]["questionUid"], "q_admin_authoring_1")
        self.assertEqual(payload["sourceSummary"]["syncStatus"], "mismatch")
        self.assertTrue(payload["sourceSummary"]["hasDatabase"])

    def test_publish_existing_question_keeps_question_uid_when_coordinates_change(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/publish",
            json=self._build_payload(year=2026, questionId=18, title="录题加载测试题 - 已迁移"),
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["question"]["questionUid"], "q_admin_authoring_1")
        self.assertEqual(payload["question"]["year"], 2026)
        self.assertEqual(payload["question"]["questionId"], 18)
        self.assertEqual(payload["sourceSummary"]["syncStatus"], "synced")

        reload_response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/q_admin_authoring_1",
            headers=self._admin_headers(),
        )
        self.assertEqual(reload_response.status_code, 200)
        reloaded = reload_response.json()["question"]
        self.assertEqual(reloaded["questionUid"], "q_admin_authoring_1")
        self.assertEqual(reloaded["year"], 2026)
        self.assertEqual(reloaded["questionId"], 18)


if __name__ == "__main__":
    unittest.main()
