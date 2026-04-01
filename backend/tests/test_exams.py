import json
import os
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.models import ExamSession, Question


class ExamsApiTestCase(unittest.TestCase):
    def assert_not_contains_legacy_keys(self, payload: object, *keys: str) -> None:
        encoded = json.dumps(payload, ensure_ascii=False)
        for key in keys:
            self.assertNotIn(f'"{key}"', encoded)

    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="exam-tests-", suffix=".db", delete=False)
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
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        self.engine.dispose()
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def _seed_questions(self) -> None:
        with self.SessionLocal() as db:
            db.add_all(
                [
                    Question(
                        question_uid="q_exam_2024_choice_1",
                        year=2024,
                        question_id=1,
                        type="choice",
                        subject="cn",
                        title="2024 选择题 1",
                        stem="2024 第一题题干",
                        analysis="2024 第一题解析",
                        point_ids=["CN-1-1"],
                        options=[
                            {"key": "A", "text": "选项 A"},
                            {"key": "B", "text": "选项 B"},
                            {"key": "C", "text": "选项 C"},
                            {"key": "D", "text": "选项 D"},
                        ],
                        answer="A",
                        sub_questions=[],
                    ),
                    Question(
                        question_uid="q_exam_choice_1",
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
                    Question(
                        question_uid="q_exam_choice_2",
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
                    Question(
                        question_uid="q_exam_subjective_41",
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
        payload = {
            "account": "exam_user",
            "password": "exam123456",
            "name": "考试用户",
        }
        response = self.client.post(f"{settings.api_v1_prefix}/auth/register", json=payload)
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def test_login_required_for_exam_endpoints(self) -> None:
        response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/current")
        self.assertEqual(response.status_code, 401)

    def test_create_exam_session_and_resume_current(self) -> None:
        headers = self._register_and_get_auth_headers()

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assert_not_contains_legacy_keys(
            data,
            "question_uid",
            "question_id",
            "point_ids",
            "sub_questions",
            "duration_minutes",
            "started_at",
            "expires_at",
        )
        self.assertEqual(data["session"]["status"], "in_progress")
        self.assertEqual(len(data["items"]), 3)
        self.assertEqual(data["items"][0]["questionUid"], "q_exam_choice_1")

        current_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/current", headers=headers)
        self.assertEqual(current_response.status_code, 200)
        self.assertEqual(current_response.json()["session"]["id"], data["session"]["id"])

        duplicate_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(duplicate_response.status_code, 409)

    def test_save_answers_submit_and_fetch_result(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025, "durationMinutes": 180},
            headers=headers,
        )
        session_id = create_response.json()["session"]["id"]

        save_choice_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_choice_1",
            json={"selectedOption": "A", "subjectiveAnswer": "", "isMarked": True},
            headers=headers,
        )
        self.assertEqual(save_choice_response.status_code, 200)
        self.assertEqual(save_choice_response.json()["answer"]["selectedOption"], "A")
        self.assertTrue(save_choice_response.json()["answer"]["isMarked"])

        save_wrong_choice_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_choice_2",
            json={"selectedOption": "C", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_wrong_choice_response.status_code, 200)

        save_subjective_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41",
            json={"selectedOption": "", "subjectiveAnswer": "这是主观题答案", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_subjective_response.status_code, 200)
        self.assertEqual(save_subjective_response.json()["answer"]["subjectiveAnswer"], "这是主观题答案")

        detail_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/{session_id}", headers=headers)
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(len(detail_response.json()["answers"]), 3)

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)
        self.assertEqual(submit_response.json()["status"], "submitted")

        save_after_submit_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_choice_1",
            json={"selectedOption": "B", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_after_submit_response.status_code, 409)

        result_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/result", headers=headers)
        self.assertEqual(result_response.status_code, 200)
        result = result_response.json()
        self.assert_not_contains_legacy_keys(
            result,
            "question_uid",
            "question_id",
            "point_ids",
            "sub_questions",
            "selected_option",
            "subjective_answer",
            "score_awarded",
            "subjective_grading_status",
            "reviewable_count",
            "subjective_pending_count",
        )
        self.assertEqual(result["session"]["objectiveScore"], 2)
        self.assertEqual(result["session"]["objectiveTotalScore"], 4)
        self.assertEqual(result["summary"]["subjectivePendingCount"], 1)
        self.assertEqual(result["summary"]["reviewableCount"], 2)
        self.assertEqual(len(result["objectiveItems"]), 2)
        self.assertEqual(result["objectiveItems"][0]["status"], "correct")
        self.assertEqual(result["objectiveItems"][1]["status"], "wrong")
        self.assertEqual(len(result["wrongItems"]), 1)
        self.assertEqual(result["wrongItems"][0]["questionUid"], "q_exam_choice_2")
        self.assertEqual(len(result["subjectiveItems"]), 1)
        self.assertEqual(result["subjectiveItems"][0]["questionUid"], "q_exam_subjective_41")

        history_response = self.client.get(f"{settings.api_v1_prefix}/exams/history", headers=headers)
        self.assertEqual(history_response.status_code, 200)
        self.assertEqual(len(history_response.json()["items"]), 1)
        self.assertGreaterEqual(history_response.json()["items"][0]["usedMinutes"], 0)
        self.assertEqual(history_response.json()["items"][0]["subjectiveAnsweredCount"], 1)
        self.assertEqual(history_response.json()["items"][0]["subjectiveTotalCount"], 1)
        self.assertFalse(history_response.json()["items"][0]["hasReviewed"])

        review_all_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review?scope=all",
            headers=headers,
        )
        self.assertEqual(review_all_response.status_code, 200)
        self.assertEqual(len(review_all_response.json()["items"]), 3)

        review_wrong_only_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review?scope=wrong_only",
            headers=headers,
        )
        self.assertEqual(review_wrong_only_response.status_code, 200)
        self.assertEqual(len(review_wrong_only_response.json()["items"]), 1)
        self.assertEqual(review_wrong_only_response.json()["items"][0]["questionUid"], "q_exam_choice_2")

        review_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review?scope=reviewable",
            headers=headers,
        )
        self.assertEqual(review_response.status_code, 200)
        self.assertTrue(review_response.json()["session"]["hasReviewed"])

        refreshed_history_response = self.client.get(f"{settings.api_v1_prefix}/exams/history", headers=headers)
        self.assertEqual(refreshed_history_response.status_code, 200)
        self.assertTrue(refreshed_history_response.json()["items"][0]["hasReviewed"])

    def test_latest_answer_overwrites_previous_save_before_submit(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        first_save_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_choice_1",
            json={"selectedOption": "A", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(first_save_response.status_code, 200)

        second_save_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_choice_1",
            json={"selectedOption": "B", "subjectiveAnswer": "", "isMarked": True},
            headers=headers,
        )
        self.assertEqual(second_save_response.status_code, 200)
        self.assertEqual(second_save_response.json()["answer"]["selectedOption"], "B")
        self.assertTrue(second_save_response.json()["answer"]["isMarked"])

        detail_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/{session_id}", headers=headers)
        self.assertEqual(detail_response.status_code, 200)
        answers = detail_response.json()["answers"]
        saved_answer = next(item for item in answers if item["questionUid"] == "q_exam_choice_1")
        self.assertEqual(saved_answer["selectedOption"], "B")
        self.assertTrue(saved_answer["isMarked"])

    def test_expired_session_is_closed_before_current_and_history_are_returned(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        with self.SessionLocal() as db:
            session = db.get(ExamSession, session_id)
            self.assertIsNotNone(session)
            session.expires_at = datetime.now(UTC) - timedelta(minutes=5)
            db.add(session)
            db.commit()

        current_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/current", headers=headers)
        self.assertEqual(current_response.status_code, 200)
        self.assertIsNone(current_response.json()["session"])

        history_response = self.client.get(f"{settings.api_v1_prefix}/exams/history", headers=headers)
        self.assertEqual(history_response.status_code, 200)
        history_items = history_response.json()["items"]
        self.assertEqual(len(history_items), 1)
        self.assertEqual(history_items[0]["id"], session_id)
        self.assertEqual(history_items[0]["status"], "expired")

    def test_same_year_new_session_is_blocked_while_subjective_grading_is_pending(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        blocked_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(blocked_response.status_code, 409)
        self.assertIn("主观题仍在批改中", blocked_response.json()["detail"]["message"])

    def test_same_year_new_session_is_blocked_until_review_finishes(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        blocked_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(blocked_response.status_code, 409)
        self.assertIn("请先完成复盘后再开始下一轮", blocked_response.json()["detail"]["message"])

    def test_same_year_new_session_is_allowed_after_review(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        review_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review?scope=reviewable",
            headers=headers,
        )
        self.assertEqual(review_response.status_code, 200)
        self.assertTrue(review_response.json()["session"]["hasReviewed"])

        allowed_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(allowed_response.status_code, 200)
        self.assertEqual(allowed_response.json()["session"]["year"], 2024)

    def test_other_year_can_still_start_when_previous_year_is_pending_review(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        other_year_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(other_year_response.status_code, 200)
        self.assertEqual(other_year_response.json()["session"]["year"], 2025)


if __name__ == "__main__":
    unittest.main()
