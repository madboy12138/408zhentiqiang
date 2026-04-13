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
from app.db.base import Base
from app.db.session import get_db
from app.models import Question
from apps.api.tests.support import ExamAwareClient, build_question


class QuestionsApiTestCase(unittest.TestCase):
    def assert_not_contains_legacy_keys(self, payload: object, *keys: str) -> None:
        encoded = json.dumps(payload, ensure_ascii=False)
        for key in keys:
            self.assertNotIn(f'"{key}"', encoded)

    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="questions-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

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
                        question_uid="q_questions_ds_2025_1",
                        year=2025,
                        question_id=1,
                        type="choice",
                        subject="ds",
                        title="链表选择题",
                        stem="关于链表的描述，哪一项正确？",
                        analysis="链表支持高效插入。",
                        point_ids=["DS-1-1"],
                        options=[
                            {"key": "A", "text": "支持高效随机访问"},
                            {"key": "B", "text": "支持高效插入"},
                            {"key": "C", "text": "连续存储"},
                            {"key": "D", "text": "固定长度"},
                        ],
                        answer="B",
                        sub_questions=[],
                    ),
                    build_question(
                        question_uid="q_questions_os_2024_2",
                        year=2024,
                        question_id=2,
                        type="subjective",
                        subject="os",
                        title="调度主观题",
                        stem="说明时间片轮转调度的基本思想。",
                        analysis="需要围绕时间片、轮换与响应性展开。",
                        point_ids=["OS-2-1"],
                        options=[],
                        answer="围绕时间片分配与轮换执行展开说明。",
                        sub_questions=[],
                    ),
                ]
            )
            db.commit()

    def test_years_list_and_filtered_queries_keep_contract(self) -> None:
        years_response = self.client.get(f"{settings.api_v1_prefix}/questions/years")
        self.assertEqual(years_response.status_code, 200)
        self.assertEqual(years_response.json()["years"], [2025, 2024])

        list_response = self.client.get(
            f"{settings.api_v1_prefix}/questions",
            params={"year": 2025, "section": "ds", "keyword": "链表"},
        )
        self.assertEqual(list_response.status_code, 200)

        payload = list_response.json()
        self.assert_not_contains_legacy_keys(payload, "question_uid", "question_id", "point_ids", "sub_questions")
        self.assertEqual(payload["filters"], {"examCode": "408", "year": 2025, "section": "ds", "keyword": "链表"})
        self.assertEqual(payload["total"], 1)
        self.assertEqual(payload["items"][0]["questionUid"], "q_questions_ds_2025_1")
        self.assertEqual(payload["items"][0]["answerType"], "single_choice")
        self.assertEqual(payload["items"][0]["questionType"], "choice")
        self.assertEqual(payload["items"][0]["section"], "ds")
        self.assertNotIn("dbId", payload["items"][0])

    def test_get_question_detail_requires_year_and_missing_question_error(self) -> None:
        detail_response = self.client.get(f"{settings.api_v1_prefix}/questions/1", params={"year": 2025})
        self.assertEqual(detail_response.status_code, 200)
        self.assert_not_contains_legacy_keys(detail_response.json(), "question_uid", "question_id", "point_ids", "sub_questions")
        self.assertEqual(detail_response.json()["title"], "链表选择题")
        self.assertEqual(detail_response.json()["questionUid"], "q_questions_ds_2025_1")
        self.assertEqual(detail_response.json()["examCode"], "408")
        self.assertNotIn("dbId", detail_response.json())

        missing_year_response = self.client.get(f"{settings.api_v1_prefix}/questions/1")
        self.assertEqual(missing_year_response.status_code, 422)

        missing_response = self.client.get(f"{settings.api_v1_prefix}/questions/99", params={"year": 2025})
        self.assertEqual(missing_response.status_code, 404)
        self.assertEqual(missing_response.json()["detail"], "题目不存在")

    def test_batch_questions_returns_unique_requested_uids_in_order(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/questions/batch",
            json={
                "questionUids": [
                    "q_questions_os_2024_2",
                    "missing-question",
                    "q_questions_ds_2025_1",
                    "q_questions_os_2024_2",
                ]
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assert_not_contains_legacy_keys(payload, "question_uid", "question_id", "point_ids", "sub_questions")
        self.assertEqual(
            [item["questionUid"] for item in payload["items"]],
            ["q_questions_os_2024_2", "q_questions_ds_2025_1"],
        )

    def test_batch_questions_validates_empty_and_too_large_payloads(self) -> None:
        empty_response = self.client.post(
            f"{settings.api_v1_prefix}/questions/batch",
            json={"questionUids": []},
        )
        self.assertEqual(empty_response.status_code, 422)

        large_response = self.client.post(
            f"{settings.api_v1_prefix}/questions/batch",
            json={"questionUids": [f"q-{index}" for index in range(201)]},
        )
        self.assertEqual(large_response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
