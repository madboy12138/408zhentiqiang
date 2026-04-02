import json
import os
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


class AdminAuthoringApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="admin-authoring-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        Base.metadata.create_all(bind=self.engine)
        self._seed_admin_and_question()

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
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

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

    def test_load_existing_question_draft_uses_camel_case_contract(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/load",
            params={"year": 2025, "questionId": 8},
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
        self.assertEqual(payload["question"]["questionId"], 8)
        self.assertEqual(payload["question"]["questionUid"], "q_admin_authoring_1")

    def test_load_existing_question_draft_rejects_legacy_snake_case_query(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/load",
            params={"year": 2025, "question_id": 8},
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 422)
        self.assertIn("questionId", json.dumps(response.json(), ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
