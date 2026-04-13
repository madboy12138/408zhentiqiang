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
from app.models import Question, User, UserAnswerSubmission, UserQuestionTag, WrongBookItem
from apps.api.tests.support import ExamAwareClient, build_question


class LearningStatsApiTestCase(unittest.TestCase):
    def assert_not_contains_legacy_keys(self, payload: object, *keys: str) -> None:
        encoded = json.dumps(payload, ensure_ascii=False)
        for key in keys:
            self.assertNotIn(f'"{key}"', encoded)

    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="learning-stats-tests-", suffix=".db", delete=False)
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
                        question_uid="q_stats_ds_choice",
                        year=2025,
                        question_id=1,
                        type="choice",
                        subject="ds",
                        title="数据结构选择题",
                        stem="顺序表的特点是什么？",
                        analysis="考查逻辑结构与存储结构。",
                        point_ids=["DS-1-1"],
                        options=[
                            {"key": "A", "text": "随机访问高效"},
                            {"key": "B", "text": "插入删除高效"},
                        ],
                        answer="A",
                        sub_questions=[],
                    ),
                    build_question(
                        question_uid="q_stats_os_subjective",
                        year=2025,
                        question_id=2,
                        type="subjective",
                        subject="os",
                        title="操作系统主观题",
                        stem="说明死锁产生的必要条件。",
                        analysis="从互斥、占有并等待等角度作答。",
                        point_ids=["OS-1-1"],
                        options=[],
                        answer="从四个必要条件展开说明。",
                        sub_questions=[],
                    ),
                ]
            )
            db.commit()

    def _register_and_get_auth_headers(self, account: str = "stats_user") -> tuple[dict[str, str], int]:
        response = self.client.post(
            f"{settings.api_v1_prefix}/auth/register",
            json={"account": account, "password": "stats123456", "name": "统计用户"},
        )
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        with self.SessionLocal() as db:
            user_id = db.scalar(select(User.id).where(User.account == account))
        return {"Authorization": f"Bearer {token}"}, int(user_id)

    def _seed_learning_data(self, user_id: int) -> None:
        with self.SessionLocal() as db:
            db.add_all(
                [
                    UserQuestionTag(
                        user_id=user_id,
                        exam_code="408",
                        question_uid="q_stats_ds_choice",
                        year=2025,
                        question_id=1,
                        tag="correct",
                    ),
                    UserQuestionTag(
                        user_id=user_id,
                        exam_code="408",
                        question_uid="q_stats_os_subjective",
                        year=2025,
                        question_id=2,
                        tag="wrong",
                    ),
                    WrongBookItem(
                        user_id=user_id,
                        exam_code="408",
                        question_uid="q_stats_os_subjective",
                        year=2025,
                        question_id=2,
                        count=2,
                    ),
                    UserAnswerSubmission(
                        user_id=user_id,
                        exam_code="408",
                        question_uid="q_stats_ds_choice",
                        year=2025,
                        question_id=1,
                        question_type="choice",
                        selected_option="A",
                        subjective_answer="",
                        is_correct=True,
                    ),
                    UserAnswerSubmission(
                        user_id=user_id,
                        exam_code="408",
                        question_uid="q_stats_os_subjective",
                        year=2025,
                        question_id=2,
                        question_type="subjective",
                        selected_option="",
                        subjective_answer="死锁包括互斥、占有并等待、不可剥夺、循环等待。",
                        is_correct=None,
                    ),
                ]
            )
            db.commit()

    def test_learning_overview_keeps_subject_and_overall_shape(self) -> None:
        headers, user_id = self._register_and_get_auth_headers()
        self._seed_learning_data(user_id)

        response = self.client.get(f"{settings.api_v1_prefix}/stats/overview", params={"year": 2025}, headers=headers)
        self.assertEqual(response.status_code, 200)

        payload = response.json()
        self.assert_not_contains_legacy_keys(
            payload,
            "total_questions",
            "submitted_questions",
            "coverage_rate",
            "objective_submitted_questions",
            "subjective_submitted_questions",
            "correct_questions",
            "wrong_questions",
            "objective_accuracy",
            "objective_error_rate",
            "objective_attempt_count",
            "correct_attempts",
            "wrong_attempts",
            "attempt_accuracy",
            "attempt_error_rate",
            "wrong_collected",
        )
        self.assertEqual(payload["filters"], {"examCode": "408", "year": 2025})

        overview = payload["overview"]
        self.assertEqual(overview["totalQuestions"], 2)
        self.assertEqual(overview["submittedQuestions"], 2)
        self.assertEqual(overview["objectiveSubmittedQuestions"], 1)
        self.assertEqual(overview["subjectiveSubmittedQuestions"], 1)
        self.assertEqual(overview["correctQuestions"], 1)
        self.assertEqual(overview["wrongCollected"], 1)
        self.assertEqual(overview["statuses"]["correct"], 1)
        self.assertEqual(overview["statuses"]["wrong"], 1)
        self.assertEqual(overview["statuses"]["unanswered"], 0)
        self.assertEqual(overview["coverageRate"], 100.0)

        sections = {item["section"]: item for item in payload["sections"]}
        self.assertEqual(sections["ds"]["label"], "数据结构")
        self.assertEqual(sections["ds"]["totalQuestions"], 1)
        self.assertEqual(sections["ds"]["objectiveAccuracy"], 100.0)
        self.assertEqual(sections["os"]["label"], "操作系统")
        self.assertEqual(sections["os"]["subjectiveSubmittedQuestions"], 1)
        self.assertEqual(sections["os"]["wrongCollected"], 1)


if __name__ == "__main__":
    unittest.main()
