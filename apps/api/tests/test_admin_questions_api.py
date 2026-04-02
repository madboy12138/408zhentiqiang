import os
import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.models import Question, User
from app.services import question_authoring
from app.services.authoring import admin_questions as admin_questions_service


class AdminQuestionsApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="admin-questions-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.temp_source_root = Path(tempfile.mkdtemp(prefix="admin-questions-source-"))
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
        self._original_get_question_source_path = admin_questions_service.get_question_source_path
        self._original_build_admin_question_target_path = admin_questions_service.build_admin_question_target_path
        self._original_update_question_row = admin_questions_service.update_question_row

        def get_question_source_path(year: int, question_id: int):
          return self.temp_source_root / str(year) / f"{question_id}.md"

        def build_admin_question_target_path(row: dict, source_root=None):
          return str((self.temp_source_root / str(row["year"]) / f'{row["question_id"]}.md').resolve())

        def update_question_row(db, *, question_uid: str, row: dict):
          return question_authoring.update_question_row(
              db,
              question_uid=question_uid,
              row=row,
              source_root=self.temp_source_root,
          )

        admin_questions_service.get_question_source_path = get_question_source_path
        admin_questions_service.build_admin_question_target_path = build_admin_question_target_path
        admin_questions_service.update_question_row = update_question_row

    def _restore_question_source_root(self) -> None:
        admin_questions_service.get_question_source_path = self._original_get_question_source_path
        admin_questions_service.build_admin_question_target_path = self._original_build_admin_question_target_path
        admin_questions_service.update_question_row = self._original_update_question_row

    def _seed_admin_and_question(self) -> None:
        with self.SessionLocal() as db:
            db.add(
                User(
                    account="admin_questions_user",
                    name="题库管理员",
                    password_hash=hash_password("admin123456"),
                    role="admin",
                )
            )
            db.add(
                Question(
                    question_uid="q_admin_manage_1",
                    year=2025,
                    question_id=1,
                    type="choice",
                    subject="ds",
                    title="管理台题目",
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

    def _admin_headers(self) -> dict[str, str]:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/auth/login",
            json={"account": "admin_questions_user", "password": "admin123456"},
        )
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def _build_payload(self, **overrides) -> dict:
        payload = {
            "year": 2025,
            "questionId": 1,
            "type": "choice",
            "subject": "ds",
            "title": "管理台题目",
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
        }
        payload.update(overrides)
        return payload

    def test_update_admin_question_success_response_has_no_migration_summary(self) -> None:
        response = self.client.put(
            f"{settings.api_v1_prefix}/admin/questions/q_admin_manage_1",
            json=self._build_payload(title="管理台题目 - 已更新"),
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["message"], "题目内容已更新。")
        self.assertEqual(payload["question"]["title"], "管理台题目 - 已更新")
        self.assertNotIn("migrationSummary", payload)

    def test_update_admin_question_rejects_identity_change(self) -> None:
        response = self.client.put(
            f"{settings.api_v1_prefix}/admin/questions/q_admin_manage_1",
            json=self._build_payload(year=2026, questionId=88),
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"], "题库管理台不支持调整年份或题号，请改回原编号后再保存")

        detail_response = self.client.get(
            f"{settings.api_v1_prefix}/admin/questions/q_admin_manage_1",
            headers=self._admin_headers(),
        )
        self.assertEqual(detail_response.status_code, 200)
        detail = detail_response.json()["question"]
        self.assertEqual(detail["year"], 2025)
        self.assertEqual(detail["questionId"], 1)


if __name__ == "__main__":
    unittest.main()
