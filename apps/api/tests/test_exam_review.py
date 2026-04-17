import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.models import ExamSession, Question
from app.services import subjective_grading_service
from tests.support import ExamAwareClient, build_question


class ExamReviewApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="exam-review-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.original_subjective_session_local = subjective_grading_service.SessionLocal
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        subjective_grading_service.SessionLocal = self.SessionLocal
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
        self._wait_for_subjective_workers()
        self.engine.dispose()
        subjective_grading_service.SessionLocal = self.original_subjective_session_local
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def _wait_for_subjective_workers(self, timeout_seconds: float = 2.0) -> None:
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            with subjective_grading_service._running_session_lock:
                if not subjective_grading_service._running_session_ids:
                    return
            time.sleep(0.05)

    def _seed_questions(self) -> None:
        with self.SessionLocal() as db:
            db.add_all(
                [
                    build_question(
                        question_uid="q_review_choice_correct",
                        year=2025,
                        question_id=1,
                        type="choice",
                        subject="ds",
                        title="选择题 1",
                        stem="第一题题干",
                        analysis="第一题解析",
                        point_ids=["408-DS-1-1"],
                        options=[
                            {"key": "A", "text": "选项 A"},
                            {"key": "B", "text": "选项 B"},
                            {"key": "C", "text": "选项 C"},
                            {"key": "D", "text": "选项 D"},
                        ],
                        answer="A",
                        sub_questions=[],
                    ),
                    build_question(
                        question_uid="q_review_choice_wrong",
                        year=2025,
                        question_id=2,
                        type="choice",
                        subject="co",
                        title="选择题 2",
                        stem="第二题题干",
                        analysis="第二题解析",
                        point_ids=["408-CO-1-1"],
                        options=[
                            {"key": "A", "text": "选项 A"},
                            {"key": "B", "text": "选项 B"},
                            {"key": "C", "text": "选项 C"},
                            {"key": "D", "text": "选项 D"},
                        ],
                        answer="B",
                        sub_questions=[],
                    ),
                    build_question(
                        question_uid="q_review_subjective",
                        year=2025,
                        question_id=41,
                        type="subjective",
                        subject="os",
                        title="主观题 41",
                        stem="主观题题干",
                        analysis="主观题解析",
                        point_ids=["408-OS-1-1"],
                        options=[],
                        answer="",
                        sub_questions=[{"id": 1, "stem": "请回答", "answer": ""}],
                    ),
                    build_question(
                        question_uid="q_review_333_choice_wrong",
                        exam_code="333",
                        year=2026,
                        question_id=1,
                        type="choice",
                        subject="principles",
                        title="333 选择题 1",
                        stem="333 第一题题干",
                        analysis="333 第一题解析",
                        point_ids=["333-EP-1-1"],
                        options=[
                            {"key": "A", "text": "选项 A"},
                            {"key": "B", "text": "选项 B"},
                            {"key": "C", "text": "选项 C"},
                            {"key": "D", "text": "选项 D"},
                        ],
                        answer="B",
                        sub_questions=[],
                        score=5,
                    ),
                    build_question(
                        question_uid="q_review_333_subjective",
                        exam_code="333",
                        year=2026,
                        question_id=31,
                        type="subjective",
                        subject="principles",
                        title="333 综合题 31",
                        stem="论述启发性教学原则的基本要求。",
                        analysis="说明原理与运用。",
                        point_ids=["333-EP-4-1"],
                        options=[],
                        answer="参考答案",
                        sub_questions=[{"id": 1, "stem": "论述启发性教学原则", "answer": ""}],
                        score=30,
                    ),
                ]
            )
            db.commit()

    def _register_and_get_auth_headers(self, account: str) -> dict[str, str]:
        payload = {
            "account": account,
            "password": "exam123456",
            "name": f"{account}_name",
        }
        response = self.client.post(f"{settings.api_v1_prefix}/auth/register", json=payload)
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def _create_submitted_session(self, headers: dict[str, str]) -> int:
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        correct_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_review_choice_correct",
            json={"selectedOption": "A", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(correct_response.status_code, 200)

        wrong_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_review_choice_wrong",
            json={"selectedOption": "C", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(wrong_response.status_code, 200)

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)
        return session_id

    def test_review_returns_wrong_choice_and_subjective_items(self) -> None:
        headers = self._register_and_get_auth_headers("review_user_one")
        session_id = self._create_submitted_session(headers)

        with self.SessionLocal() as db:
            session = db.get(ExamSession, session_id)
            self.assertIsNotNone(session)
            self.assertIsNone(session.reviewed_at)

        review_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review", headers=headers)
        self.assertEqual(review_response.status_code, 200)
        payload = review_response.json()
        self.assertEqual(payload["summary"]["totalReviewItems"], 2)
        self.assertEqual(
            [item["questionUid"] for item in payload["items"]],
            ["q_review_choice_wrong", "q_review_subjective"],
        )
        self.assertEqual(payload["items"][0]["selectedOption"], "C")
        self.assertEqual(payload["items"][1]["answerType"], "structured_text")
        self.assertEqual(payload["items"][1]["questionType"], "comprehensive")
        self.assertNotIn("reviewStatus", payload["items"][0])
        self.assertEqual(payload["summary"], {"totalReviewItems": 2})
        self.assertTrue(payload["session"]["hasReviewed"])
        self.assertTrue(payload["session"]["reviewedAt"])

        with self.SessionLocal() as db:
            session = db.get(ExamSession, session_id)
            self.assertIsNotNone(session)
            self.assertIsNotNone(session.reviewed_at)

    def test_review_supports_333_section_labels(self) -> None:
        headers = self._register_and_get_auth_headers("review_user_333")
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"examCode": "333", "mode": "year_full", "year": 2026},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        wrong_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_review_333_choice_wrong",
            params={"examCode": "333"},
            json={"selectedOption": "A", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(wrong_response.status_code, 200)

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit",
                params={"examCode": "333"},
                headers=headers,
            )
        self.assertEqual(submit_response.status_code, 200)

        with patch("app.services.exam_review_service.queue_subjective_grading_for_session", return_value=True):
            review_response = self.client.get(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review",
                params={"examCode": "333"},
                headers=headers,
            )
        self.assertEqual(review_response.status_code, 200)
        payload = review_response.json()
        self.assertEqual(
            [item["questionUid"] for item in payload["items"]],
            ["q_review_333_choice_wrong", "q_review_333_subjective"],
        )
        self.assertEqual(payload["items"][0]["sectionLabel"], "教育学原理")
        self.assertEqual(payload["items"][1]["sectionLabel"], "教育学原理")
        self.assertEqual(payload["items"][1]["questionType"], "comprehensive")
        self.assertEqual(payload["summary"], {"totalReviewItems": 2})

    def test_in_progress_session_cannot_open_review(self) -> None:
        headers = self._register_and_get_auth_headers("review_user_three")
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        review_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review", headers=headers)
        self.assertEqual(review_response.status_code, 409)

    def test_review_is_not_visible_to_other_users(self) -> None:
        owner_headers = self._register_and_get_auth_headers("review_user_four_owner")
        stranger_headers = self._register_and_get_auth_headers("review_user_four_stranger")
        session_id = self._create_submitted_session(owner_headers)

        review_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review",
            headers=stranger_headers,
        )
        self.assertEqual(review_response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
