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
from app.db.base import Base
from app.db.session import get_db
from tests.support import ExamAwareClient, build_question


class ErrorsApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="errors-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.engine = create_engine(
            f"sqlite:///{Path(self.temp_db.name).as_posix()}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        Base.metadata.create_all(bind=self.engine)
        self._seed_questions()

        self.app = FastAPI()
        self.app.include_router(api_router, prefix=settings.api_v1_prefix)

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        self.app.dependency_overrides[get_db] = override_get_db
        self.client = ExamAwareClient(TestClient(self.app))

    def tearDown(self) -> None:
        self.client.close()
        self.engine.dispose()
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def _seed_questions(self) -> None:
        with self.SessionLocal() as db:
            db.add_all(
                [
                    build_question(
                        question_uid="q_ds_point_a_1",
                        year=2024,
                        question_id=1,
                        type="choice",
                        subject="ds",
                        title="考点 A 第一题",
                        stem="在讲义考点 A 下的一道基础选择题，用来覆盖最简单的情况。",
                        analysis="解析",
                        point_ids=["408-DS-1-1"],
                        options=[{"key": "A", "text": "A"}, {"key": "B", "text": "B"}],
                        answer="A",
                        sub_questions=[],
                    ),
                    build_question(
                        question_uid="q_ds_point_a_2",
                        year=2025,
                        question_id=2,
                        type="choice",
                        subject="ds",
                        title="考点 A 第二题",
                        stem="同样挂在考点 A 下的进阶题。",
                        analysis="解析",
                        point_ids=["408-DS-1-1", "408-DS-1-2"],
                        options=[{"key": "A", "text": "A"}, {"key": "B", "text": "B"}],
                        answer="B",
                        sub_questions=[],
                    ),
                    build_question(
                        question_uid="q_ds_point_b_1",
                        year=2024,
                        question_id=3,
                        type="choice",
                        subject="ds",
                        title="考点 B 第一题",
                        stem="挂在另一个考点 B 下的题。",
                        analysis="解析",
                        point_ids=["408-DS-2-1"],
                        options=[{"key": "A", "text": "A"}, {"key": "B", "text": "B"}],
                        answer="A",
                        sub_questions=[],
                    ),
                ]
            )
            db.commit()

    def _register_and_get_auth_headers(self, account: str) -> dict[str, str]:
        payload = {"account": account, "password": "exam123456", "name": f"{account}_name"}
        response = self.client.post(f"{settings.api_v1_prefix}/auth/register", json=payload)
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def _add_wrong_book(self, headers: dict[str, str], question_uid: str, count: int = 1) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/wrong-book/{question_uid}?count={count}",
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)

    def test_by_point_returns_only_errors_matching_the_point(self) -> None:
        headers = self._register_and_get_auth_headers("errors_user_1")

        self._add_wrong_book(headers, "q_ds_point_a_1", count=2)
        self._add_wrong_book(headers, "q_ds_point_a_2", count=1)
        self._add_wrong_book(headers, "q_ds_point_b_1", count=5)

        response = self.client.get(
            f"{settings.api_v1_prefix}/errors/by-point",
            params={"pointId": "408-DS-1-1"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()

        self.assertEqual(body["pointId"], "408-DS-1-1")
        self.assertEqual(body["examCode"], "408")
        self.assertEqual(body["totalErrors"], 2)

        returned_uids = {item["questionUid"] for item in body["recentErrors"]}
        self.assertEqual(returned_uids, {"q_ds_point_a_1", "q_ds_point_a_2"})

        for item in body["recentErrors"]:
            self.assertIn("year", item)
            self.assertIn("questionSnippet", item)
            self.assertIn("lastWrongAt", item)
            self.assertIn("count", item)

        self.assertIn("goToErrorCenterUrl", body)
        self.assertIn("pointId=408-DS-1-1", body["goToErrorCenterUrl"])

    def test_by_point_returns_empty_list_when_no_matching_errors(self) -> None:
        headers = self._register_and_get_auth_headers("errors_user_2")
        self._add_wrong_book(headers, "q_ds_point_b_1")

        response = self.client.get(
            f"{settings.api_v1_prefix}/errors/by-point",
            params={"pointId": "408-DS-1-1"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["totalErrors"], 0)
        self.assertEqual(body["recentErrors"], [])

    def test_by_point_respects_limit(self) -> None:
        headers = self._register_and_get_auth_headers("errors_user_3")
        self._add_wrong_book(headers, "q_ds_point_a_1")
        self._add_wrong_book(headers, "q_ds_point_a_2")

        response = self.client.get(
            f"{settings.api_v1_prefix}/errors/by-point",
            params={"pointId": "408-DS-1-1", "limit": 1},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["totalErrors"], 2)
        self.assertEqual(len(body["recentErrors"]), 1)

    def test_by_point_does_not_leak_across_users(self) -> None:
        headers_a = self._register_and_get_auth_headers("errors_user_a")
        headers_b = self._register_and_get_auth_headers("errors_user_b")

        self._add_wrong_book(headers_a, "q_ds_point_a_1")

        response = self.client.get(
            f"{settings.api_v1_prefix}/errors/by-point",
            params={"pointId": "408-DS-1-1"},
            headers=headers_b,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["totalErrors"], 0)

    def test_by_point_requires_auth(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/errors/by-point",
            params={"pointId": "408-DS-1-1"},
        )
        self.assertIn(response.status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
