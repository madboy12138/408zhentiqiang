import json
import os
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.models import Question, UserQuestionTag
from apps.api.tests.support import ExamAwareClient, build_question


class AnswersApiTestCase(unittest.TestCase):
    def assert_not_contains_legacy_keys(self, payload: object, *keys: str) -> None:
        encoded = json.dumps(payload, ensure_ascii=False)
        for key in keys:
            self.assertNotIn(f'"{key}"', encoded)

    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="answers-tests-", suffix=".db", delete=False)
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
                        question_uid="q_answers_choice",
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
                        question_uid="q_answers_subjective",
                        year=2025,
                        question_id=41,
                        type="subjective",
                        subject="os",
                        title="主观题 41",
                        stem="主观题题干",
                        analysis="主观题解析",
                        point_ids=["OS-1-1"],
                        options=[],
                        answer="",
                        sub_questions=[{"id": 1, "stem": "请回答", "answer": ""}],
                    ),
                ]
            )
            db.commit()

    def _register_and_get_auth_headers(self) -> dict[str, str]:
        response = self.client.post(
            f"{settings.api_v1_prefix}/auth/register",
            json={
                "account": "answers_user",
                "password": "answers123456",
                "name": "答案用户",
            },
        )
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def test_tags_and_submissions_keep_latest_record_shape(self) -> None:
        headers = self._register_and_get_auth_headers()

        tag_response = self.client.put(
            f"{settings.api_v1_prefix}/answers/q_answers_choice/tag",
            json={"tag": "answered"},
            headers=headers,
        )
        self.assertEqual(tag_response.status_code, 200)

        tags_response = self.client.get(f"{settings.api_v1_prefix}/answers/tags", headers=headers)
        self.assertEqual(tags_response.status_code, 200)
        self.assertEqual(tags_response.json()["items"][0]["tag"], "answered")

        first_submit_response = self.client.post(
            f"{settings.api_v1_prefix}/answers/submit",
            json={
                "questionUid": "q_answers_choice",
                "selectedOption": "A",
                "subjectiveAnswer": "",
            },
            headers=headers,
        )
        self.assertEqual(first_submit_response.status_code, 200)
        self.assertTrue(first_submit_response.json()["isCorrect"])
        self.assert_not_contains_legacy_keys(first_submit_response.json(), "question_uid", "selected_option", "subjective_answer")

        second_submit_response = self.client.post(
            f"{settings.api_v1_prefix}/answers/submit",
            json={
                "questionUid": "q_answers_choice",
                "selectedOption": "B",
                "subjectiveAnswer": "",
            },
            headers=headers,
        )
        self.assertEqual(second_submit_response.status_code, 200)
        self.assertFalse(second_submit_response.json()["isCorrect"])

        subjective_submit_response = self.client.post(
            f"{settings.api_v1_prefix}/answers/submit",
            json={
                "questionUid": "q_answers_subjective",
                "selectedOption": "",
                "subjectiveAnswer": "主观题答案",
            },
            headers=headers,
        )
        self.assertEqual(subjective_submit_response.status_code, 200)

        submissions_response = self.client.get(f"{settings.api_v1_prefix}/answers/submissions", headers=headers)
        self.assertEqual(submissions_response.status_code, 200)
        self.assert_not_contains_legacy_keys(
            submissions_response.json(),
            "question_uid",
            "question_id",
            "selected_option",
            "subjective_answer",
            "submitted_at",
            "attempt_count",
        )
        items = submissions_response.json()["items"]
        self.assertEqual(len(items), 2)

        choice_item = next(item for item in items if item["questionUid"] == "q_answers_choice")
        subjective_item = next(item for item in items if item["questionUid"] == "q_answers_subjective")
        self.assertEqual(choice_item["attemptCount"], 2)
        self.assertEqual(choice_item["selectedOption"], "B")
        self.assertFalse(choice_item["isCorrect"])
        self.assertEqual(subjective_item["subjectiveAnswer"], "主观题答案")

    def test_unanswered_tag_clears_existing_tag_record(self) -> None:
        headers = self._register_and_get_auth_headers()

        save_response = self.client.put(
            f"{settings.api_v1_prefix}/answers/q_answers_choice/tag",
            json={"tag": "wrong"},
            headers=headers,
        )
        self.assertEqual(save_response.status_code, 200)

        clear_response = self.client.put(
            f"{settings.api_v1_prefix}/answers/q_answers_choice/tag",
            json={"tag": "unanswered"},
            headers=headers,
        )
        self.assertEqual(clear_response.status_code, 200)
        self.assertEqual(clear_response.json()["tag"], "unanswered")

        tags_response = self.client.get(f"{settings.api_v1_prefix}/answers/tags", headers=headers)
        self.assertEqual(tags_response.status_code, 200)
        self.assertEqual(tags_response.json()["items"], [])

        with self.SessionLocal() as db:
            rows = db.scalars(select(UserQuestionTag)).all()
        self.assertEqual(rows, [])

    def test_submit_answer_rejects_legacy_snake_case_payload(self) -> None:
        headers = self._register_and_get_auth_headers()

        response = self.client.post(
            f"{settings.api_v1_prefix}/answers/submit",
            json={
                "question_uid": "q_answers_choice",
                "selected_option": "A",
                "subjective_answer": "",
            },
            headers=headers,
        )

        self.assertEqual(response.status_code, 422)
        self.assertIn("questionUid", json.dumps(response.json(), ensure_ascii=False))

if __name__ == "__main__":
    unittest.main()
