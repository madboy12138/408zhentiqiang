import os
import tempfile
import time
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
from app.services import subjective_grading_service
from apps.api.tests.support import ExamAwareClient, build_question


class WrongBookApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="wrong-book-tests-", suffix=".db", delete=False)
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
                        question_uid="q_wrong_book_choice_1",
                        year=2025,
                        question_id=1,
                        type="choice",
                        subject="ds",
                        title="选择题 1",
                        stem="第一题题干",
                        analysis="第一题解析",
                        point_ids=["DS-1-1"],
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
                        question_uid="q_wrong_book_choice_2",
                        year=2025,
                        question_id=2,
                        type="choice",
                        subject="co",
                        title="选择题 2",
                        stem="第二题题干",
                        analysis="第二题解析",
                        point_ids=["CO-1-1"],
                        options=[
                            {"key": "A", "text": "选项 A"},
                            {"key": "B", "text": "选项 B"},
                            {"key": "C", "text": "选项 C"},
                            {"key": "D", "text": "选项 D"},
                        ],
                        answer="B",
                        sub_questions=[],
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

    def test_mock_exam_wrong_answers_do_not_auto_add_to_wrong_book(self) -> None:
        headers = self._register_and_get_auth_headers("wrong_book_exam_user")

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        save_wrong_choice_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_wrong_book_choice_2",
            json={"selectedOption": "C", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_wrong_choice_response.status_code, 200)

        save_correct_choice_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_wrong_book_choice_1",
            json={"selectedOption": "A", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_correct_choice_response.status_code, 200)

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        result_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/result", headers=headers)
        self.assertEqual(result_response.status_code, 200)
        result = result_response.json()
        wrong_uids = [item["questionUid"] for item in result["wrongItems"]]
        self.assertIn("q_wrong_book_choice_2", wrong_uids)

        wrong_book_response = self.client.get(f"{settings.api_v1_prefix}/wrong-book", headers=headers)
        self.assertEqual(wrong_book_response.status_code, 200)
        self.assertEqual(wrong_book_response.json()["items"], [])

    def test_wrong_book_add_remove_and_deduplicate_by_question_uid(self) -> None:
        headers = self._register_and_get_auth_headers("wrong_book_manual_user")

        add_response = self.client.post(
            f"{settings.api_v1_prefix}/wrong-book/q_wrong_book_choice_2?count=1",
            headers=headers,
        )
        self.assertEqual(add_response.status_code, 200)
        self.assertEqual(add_response.json()["questionUid"], "q_wrong_book_choice_2")

        add_again_response = self.client.post(
            f"{settings.api_v1_prefix}/wrong-book/q_wrong_book_choice_2?count=3",
            headers=headers,
        )
        self.assertEqual(add_again_response.status_code, 200)

        wrong_book_response = self.client.get(f"{settings.api_v1_prefix}/wrong-book", headers=headers)
        self.assertEqual(wrong_book_response.status_code, 200)
        items = wrong_book_response.json()["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["questionUid"], "q_wrong_book_choice_2")
        self.assertEqual(items[0]["count"], 3)

        remove_response = self.client.delete(
            f"{settings.api_v1_prefix}/wrong-book/q_wrong_book_choice_2",
            headers=headers,
        )
        self.assertEqual(remove_response.status_code, 200)

        wrong_book_after_remove = self.client.get(f"{settings.api_v1_prefix}/wrong-book", headers=headers)
        self.assertEqual(wrong_book_after_remove.status_code, 200)
        self.assertEqual(wrong_book_after_remove.json()["items"], [])


if __name__ == "__main__":
    unittest.main()
