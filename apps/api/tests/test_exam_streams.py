import json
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
from app.core.security import decode_exam_stream_token
from app.db.base import Base
from app.db.session import get_db
from app.models import ExamSession
from app.models import Question
from app.services import subjective_grading_service
from app.services.exam_streams import publish_exam_session_event, stream_exam_events
from apps.api.tests.support import ExamAwareClient, build_question


class ExamStreamsApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="exam-stream-tests-", suffix=".db", delete=False)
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
                        question_uid="q_stream_choice_1",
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
                        question_uid="q_stream_subjective_41",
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
            "account": "stream_user",
            "password": "exam123456",
            "name": "流式用户",
        }
        response = self.client.post(f"{settings.api_v1_prefix}/auth/register", json=payload)
        self.assertEqual(response.status_code, 200)
        return {"Authorization": f"Bearer {response.json()['accessToken']}"}

    def _create_submitted_session(self, headers: dict[str, str]) -> int:
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        save_choice_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_stream_choice_1",
            json={"selectedOption": "A", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_choice_response.status_code, 200)

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)
        return session_id

    def test_create_session_stream_token(self) -> None:
        headers = self._register_and_get_auth_headers()
        session_id = self._create_submitted_session(headers)

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/streams/token",
            json={"channel": "session_result", "sessionId": session_id},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["token"])
        self.assertEqual(payload["channel"], "session_result")
        self.assertEqual(payload["sessionId"], session_id)

    def test_session_stream_receives_exam_event(self) -> None:
        headers = self._register_and_get_auth_headers()
        session_id = self._create_submitted_session(headers)

        token_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/streams/token",
            json={"channel": "session_result", "sessionId": session_id},
            headers=headers,
        )
        self.assertEqual(token_response.status_code, 200)
        token = token_response.json()["token"]
        decoded_payload = decode_exam_stream_token(token)
        self.assertEqual(decoded_payload["channel"], "session_result")
        self.assertEqual(decoded_payload["examCode"], "408")
        self.assertEqual(decoded_payload["sessionId"], session_id)

        with self.SessionLocal() as db:
            session = db.get(ExamSession, session_id)
            self.assertIsNotNone(session)
            stream = stream_exam_events(channel="session_result", user_id=int(session.user_id), session_id=session_id, exam_code="408")
            first_chunk = next(stream)
            self.assertIn("event: ping", first_chunk)
            publish_exam_session_event(db, session_id, event="session_updated")
            second_chunk = next(stream)
            stream.close()

        self.assertIn("event: session_updated", second_chunk)
        payload_line = next((line for line in second_chunk.splitlines() if line.startswith("data: ")), "")
        matched_payload = json.loads(payload_line.removeprefix("data: ").strip())
        self.assertEqual(matched_payload["sessionId"], session_id)
        self.assertEqual(matched_payload["year"], 2025)
        self.assertIn("subjectivePendingCount", matched_payload)


if __name__ == "__main__":
    unittest.main()
