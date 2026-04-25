import json
import os
import tempfile
import time
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.models import ExamSession, ExamSessionAnswer, Question, User
from app.services import subjective_grading_service
from app.services.subjective_grading_service import run_subjective_grading_for_session
from tests.support import ExamAwareClient, build_question


class ExamsApiTestCase(unittest.TestCase):
    def assert_not_contains_legacy_keys(self, payload: object, *keys: str) -> None:
        encoded = json.dumps(payload, ensure_ascii=False)
        for key in keys:
            self.assertNotIn(f'"{key}"', encoded)

    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="exam-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.temp_upload_dir = tempfile.TemporaryDirectory(prefix="exam-upload-tests-")
        self.original_upload_root = settings.upload_root
        self.original_exam_subjective_upload_dir = settings.exam_subjective_upload_dir
        self.original_subjective_ocr_api_key = settings.subjective_ocr_api_key
        self.original_subjective_session_local = subjective_grading_service.SessionLocal
        settings.upload_root = self.temp_upload_dir.name
        settings.exam_subjective_upload_dir = "subjective-ocr"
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
        settings.upload_root = self.original_upload_root
        settings.exam_subjective_upload_dir = self.original_exam_subjective_upload_dir
        settings.subjective_ocr_api_key = self.original_subjective_ocr_api_key
        subjective_grading_service.SessionLocal = self.original_subjective_session_local
        self.temp_upload_dir.cleanup()
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def _seed_questions(self) -> None:
        with self.SessionLocal() as db:
            db.add_all(
                [
                    build_question(
                        question_uid="q_exam_2024_choice_1",
                        year=2024,
                        question_id=1,
                        type="choice",
                        subject="cn",
                        title="2024 选择题 1",
                        stem="2024 第一题题干",
                        analysis="2024 第一题解析",
                        point_ids=["408-CN-1-1"],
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
                        question_uid="q_exam_choice_1",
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
                        question_uid="q_exam_choice_2",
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
                        question_uid="q_exam_subjective_41",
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
                        question_uid="q_exam_396_essay_31",
                        exam_code="396",
                        year=2025,
                        question_id=31,
                        type="subjective",
                        subject="writing",
                        title="396 写作题 31",
                        stem="请围绕效率与公平写一篇短文，要求观点明确、论证完整。",
                        analysis="评分时关注立意、论证、结构和语言表达。",
                        point_ids=["396-WR-1-1"],
                        options=[],
                        answer="文章应围绕效率与公平的关系展开，具备明确观点、论证与结论。",
                        sub_questions=[{"id": 1, "stem": "完成写作", "answer": "围绕效率与公平完成论述。"}],
                        question_type="essay",
                        grading_rubric={
                            "status": "published",
                            "totalScore": 20,
                            "subQuestions": [
                                {
                                    "label": "审题立意",
                                    "prompt": "观点明确并切题",
                                    "questionType": "reasoning",
                                    "maxScore": 5,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "中心观点",
                                            "maxScore": 5,
                                            "description": "能够提出明确观点并围绕题意展开。",
                                        }
                                    ],
                                },
                                {
                                    "label": "结构组织",
                                    "prompt": "文章结构完整，段落层次清楚。",
                                    "questionType": "reasoning",
                                    "maxScore": 5,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "论证结构",
                                            "maxScore": 5,
                                            "description": "有论点、论据和结论。",
                                        },
                                    ],
                                },
                                {
                                    "label": "论证内容",
                                    "prompt": "论据充分，论证展开完整。",
                                    "questionType": "reasoning",
                                    "maxScore": 6,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "论据展开",
                                            "maxScore": 6,
                                            "description": "论据有效，论证有展开。",
                                        }
                                    ],
                                },
                                {
                                    "label": "语言表达",
                                    "prompt": "表达通顺，衔接自然。",
                                    "questionType": "reasoning",
                                    "maxScore": 4,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "表达与衔接",
                                            "maxScore": 4,
                                            "description": "表达基本通顺，段落衔接自然。",
                                        }
                                    ],
                                },
                            ],
                            "extension": {
                                "dimensions": [
                                    {"key": "task_response", "label": "审题立意", "maxScore": 5},
                                    {"key": "organization", "label": "结构组织", "maxScore": 5},
                                    {"key": "argumentation", "label": "论证内容", "maxScore": 6},
                                    {"key": "language", "label": "语言表达", "maxScore": 4},
                                ]
                            },
                        },
                    ),
                    build_question(
                        question_uid="q_exam_333_choice_1",
                        exam_code="333",
                        year=2026,
                        question_id=1,
                        type="choice",
                        subject="principles",
                        title="333 选择题 1",
                        stem="下列关于教育活动本质的表述中，最能体现教育活动基本规定性的是（ ）。",
                        analysis="教育是有目的地培养人的社会活动。",
                        point_ids=["333-EP-1-1"],
                        options=[
                            {"key": "A", "text": "教育是个体完全自发的成长过程"},
                            {"key": "B", "text": "教育是有目的地培养人的社会活动"},
                            {"key": "C", "text": "教育等同于知识传递和技能训练"},
                            {"key": "D", "text": "教育仅指学校中的课堂教学活动"},
                        ],
                        answer="B",
                        sub_questions=[],
                        score=5,
                    ),
                    build_question(
                        question_uid="q_exam_333_subjective_31",
                        exam_code="333",
                        year=2026,
                        question_id=31,
                        type="subjective",
                        subject="principles",
                        title="333 综合题 31",
                        stem="论述启发性教学原则的基本要求，并结合课堂教学说明如何落实。",
                        analysis="需要说明原理、要求与课堂运用。",
                        point_ids=["333-EP-4-1"],
                        options=[],
                        answer="参考答案",
                        sub_questions=[{"id": 1, "stem": "论述启发性教学原则", "answer": "说明原理并结合教学运用"}],
                        grading_rubric={
                            "templateKey": "subjective_rubric",
                            "templateVersion": "v1",
                            "status": "published",
                            "totalScore": 30,
                            "subQuestions": [
                                {
                                    "label": "(1)",
                                    "prompt": "论述启发性教学原则",
                                    "questionType": "reasoning",
                                    "maxScore": 30,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "原理界定",
                                            "maxScore": 10,
                                            "description": "准确说明启发性教学原则",
                                        },
                                        {
                                            "title": "基本要求",
                                            "maxScore": 10,
                                            "description": "概括贯彻该原则的主要要求",
                                        },
                                        {
                                            "title": "教学运用",
                                            "maxScore": 10,
                                            "description": "结合课堂教学说明落实方式",
                                        },
                                    ],
                                }
                            ],
                        },
                        score=30,
                    ),
                    build_question(
                        question_uid="q_exam_301_choice_1",
                        exam_code="301",
                        year=2026,
                        question_id=1,
                        type="choice",
                        subject="advanced_math",
                        title="301 选择题 1",
                        stem="设 lim(x->0) sinx/x =（ ）",
                        analysis="基本极限等于 1。",
                        point_ids=["301-AM-1-1"],
                        options=[
                            {"key": "A", "text": "0"},
                            {"key": "B", "text": "1"},
                            {"key": "C", "text": "2"},
                            {"key": "D", "text": "不存在"},
                        ],
                        answer="B",
                        sub_questions=[],
                        score=5,
                    ),
                    build_question(
                        question_uid="q_exam_301_choice_2",
                        exam_code="301",
                        year=2026,
                        question_id=2,
                        type="choice",
                        subject="linear_algebra",
                        title="301 选择题 2",
                        stem="齐次线性方程组未知量个数大于秩时，方程组（ ）。",
                        analysis="自由变量个数大于 0，因此有无穷多解。",
                        point_ids=["301-LA-3-1"],
                        options=[
                            {"key": "A", "text": "只有零解"},
                            {"key": "B", "text": "无穷多解"},
                            {"key": "C", "text": "无解"},
                            {"key": "D", "text": "恰有两个解"},
                        ],
                        answer="B",
                        sub_questions=[],
                        score=5,
                    ),
                    build_question(
                        question_uid="q_exam_301_subjective_21",
                        exam_code="301",
                        year=2026,
                        question_id=21,
                        type="subjective",
                        subject="advanced_math",
                        title="301 解答题 21",
                        stem="求函数 f(x)=x^3-3x 的单调区间，并判断极值。",
                        analysis="先求导，再按导数符号判断单调区间和极值。",
                        point_ids=["301-AM-2-1"],
                        options=[],
                        answer="先求导函数，再根据导数符号判断单调区间，并结合驻点给出极值结论。",
                        sub_questions=[{"id": 1, "stem": "求函数单调区间与极值", "answer": "写出导数、区间和极值结论。"}],
                        grading_rubric={
                            "templateKey": "subjective_rubric",
                            "templateVersion": "v1",
                            "status": "published",
                            "totalScore": 15,
                            "subQuestions": [
                                {
                                    "label": "(1)",
                                    "prompt": "正确求导并据此分析函数的单调区间与极值。",
                                    "questionType": "reasoning",
                                    "maxScore": 15,
                                    "sourceQuestionLabels": ["(1)"],
                                    "sourceQuestionIndexes": [1],
                                    "scoringPoints": [
                                        {
                                            "title": "求导正确",
                                            "maxScore": 5,
                                            "description": "正确写出导函数并求出驻点。",
                                        },
                                        {
                                            "title": "单调区间",
                                            "maxScore": 5,
                                            "description": "根据导数符号正确判断增减区间。",
                                        },
                                        {
                                            "title": "极值结论",
                                            "maxScore": 5,
                                            "description": "明确给出极大值、极小值及对应点。",
                                        },
                                    ],
                                }
                            ],
                        },
                        score=15,
                    ),
                ]
            )
            db.commit()

    def _wait_for_subjective_workers(self, timeout_seconds: float = 2.0) -> None:
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            with subjective_grading_service._running_session_lock:
                if not subjective_grading_service._running_session_ids:
                    return
            time.sleep(0.05)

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

    def _seed_reviewed_finished_session(
        self,
        *,
        user_id: int,
        year: int,
        completion_rate: float,
        final_accuracy: float,
        duration_minutes: int = 180,
        round_no: int = 1,
        started_at: datetime | None = None,
        submitted_minutes: int = 120,
        speed_ratio: float = 0.67,
    ) -> None:
        resolved_started_at = started_at or datetime(2026, 4, 1, 9, 0, tzinfo=UTC)
        submitted_at = resolved_started_at + timedelta(minutes=submitted_minutes)
        with self.SessionLocal() as db:
            db.add(
                ExamSession(
                    user_id=user_id,
                    exam_code="408",
                    mode="year_full",
                    year=year,
                    status="submitted",
                    duration_minutes=duration_minutes,
                    standard_duration_minutes=180,
                    round_no=round_no,
                    duration_source="dynamic_v2",
                    duration_version="v2",
                    duration_snapshot={
                        "reasonSummary": "首轮使用标准时长。",
                        "reasonCodes": ["ROUND_4_PLUS" if round_no >= 4 else f"ROUND_{round_no}"],
                        "roundNo": round_no,
                        "standardDurationMinutes": 180,
                        "recommendedDurationMinutes": 180,
                        "protectionTriggered": False,
                        "roundFactor": 1.0,
                        "performanceFactor": 1.0,
                        "performanceLevel": "neutral",
                        "basedOnSessionId": None,
                        "basedOnMetrics": {},
                        "recentMetrics": {
                            "averageUsedMinutes": round(float(submitted_minutes), 1),
                            "sampleSize": 1,
                        },
                    },
                    previous_session_id=None,
                    completion_rate_snapshot=completion_rate,
                    final_accuracy_snapshot=final_accuracy,
                    speed_ratio_snapshot=speed_ratio,
                    started_at=resolved_started_at,
                    expires_at=resolved_started_at + timedelta(minutes=duration_minutes),
                    submitted_at=submitted_at,
                    reviewed_at=submitted_at + timedelta(minutes=5),
                    objective_score=2,
                    objective_total_score=4,
                )
            )
            db.commit()

    def test_login_required_for_exam_endpoints(self) -> None:
        response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/current")
        self.assertEqual(response.status_code, 401)

        landing_response = self.client.get(f"{settings.api_v1_prefix}/exams/landing")
        self.assertEqual(landing_response.status_code, 401)

    def test_create_exam_session_and_resume_current(self) -> None:
        headers = self._register_and_get_auth_headers()

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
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
        self.assertEqual(data["session"]["durationMinutes"], 180)
        self.assertEqual(data["session"]["standardDurationMinutes"], 180)
        self.assertEqual(data["session"]["roundNo"], 1)
        self.assertEqual(data["session"]["durationSource"], "dynamic_v2")
        self.assertEqual(data["session"]["durationVersion"], "v2")
        self.assertEqual(data["session"]["durationSnapshot"]["roundNo"], 1)
        self.assertEqual(data["session"]["durationSnapshot"]["recommendedDurationMinutes"], 180)
        self.assertEqual(data["session"]["durationSnapshot"]["performanceFactor"], 1.0)
        self.assertEqual(data["session"]["durationSnapshot"]["performanceLevel"], "neutral")
        self.assertEqual(len(data["items"]), 3)
        self.assertEqual(data["items"][0]["questionUid"], "q_exam_choice_1")

        current_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/current", headers=headers)
        self.assertEqual(current_response.status_code, 200)
        self.assertEqual(current_response.json()["session"]["id"], data["session"]["id"])

        duplicate_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024},
            headers=headers,
        )
        self.assertEqual(duplicate_response.status_code, 409)
        self.assertEqual(duplicate_response.json()["detail"]["reason"], "resume_session")

        landing_response = self.client.get(f"{settings.api_v1_prefix}/exams/landing", headers=headers)
        self.assertEqual(landing_response.status_code, 200)
        landing_payload = landing_response.json()
        self.assertEqual(landing_payload["currentSession"]["id"], data["session"]["id"])
        self.assertEqual(len(landing_payload["historyItems"]), 1)
        self.assertIn("examStats", landing_payload)
        self.assertIn("overviewStats", landing_payload)

    def test_abandon_exam_session_keeps_history_but_excludes_stats(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        save_choice_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_choice_1",
            json={"selectedOption": "A", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_choice_response.status_code, 200)

        abandon_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/abandon?examCode=408",
            headers=headers,
        )
        self.assertEqual(abandon_response.status_code, 200)
        self.assertEqual(abandon_response.json()["status"], "abandoned")

        current_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/current", headers=headers)
        self.assertEqual(current_response.status_code, 200)
        self.assertIsNone(current_response.json()["session"])

        history_response = self.client.get(f"{settings.api_v1_prefix}/exams/history", headers=headers)
        self.assertEqual(history_response.status_code, 200)
        history_item = history_response.json()["items"][0]
        self.assertEqual(history_item["status"], "abandoned")
        self.assertEqual(history_item["resultState"], "abandoned")
        self.assertEqual(history_item["reviewState"], "unavailable")
        self.assertEqual(history_item["answeredCount"], 1)
        self.assertEqual(history_item["totalCount"], 3)

        result_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/result?examCode=408",
            headers=headers,
        )
        self.assertEqual(result_response.status_code, 409)

        review_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review?scope=reviewable&examCode=408",
            headers=headers,
        )
        self.assertEqual(review_response.status_code, 409)

        stats_response = self.client.get(f"{settings.api_v1_prefix}/exams/stats/yearly", headers=headers)
        self.assertEqual(stats_response.status_code, 200)
        stats_payload = stats_response.json()
        self.assertEqual(stats_payload["overall"]["endedSessionCount"], 0)
        self.assertEqual(stats_payload["years"][0]["year"], 2025)
        self.assertEqual(stats_payload["years"][0]["attemptCount"], 0)

        restart_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(restart_response.status_code, 200)
        self.assertEqual(restart_response.json()["session"]["roundNo"], 1)

    def test_create_exam_session_rejects_removed_duration_minutes_field(self) -> None:
        headers = self._register_and_get_auth_headers()

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025, "durationMinutes": 180},
            headers=headers,
        )
        self.assertEqual(response.status_code, 422)

    def test_submit_exam_session_records_mock_exam_bridge_once(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        with patch("app.services.exams.lifecycle.record_mock_exam_submission_from_api") as mock_bridge:
            mock_bridge.return_value = {"matched": False}
            submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
            self.assertEqual(submit_response.status_code, 200)

            duplicate_submit_response = self.client.post(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit",
                headers=headers,
            )
            self.assertEqual(duplicate_submit_response.status_code, 200)

        self.assertEqual(mock_bridge.call_count, 1)
        self.assertEqual(mock_bridge.call_args.kwargs["session"].id, session_id)
        self.assertEqual(mock_bridge.call_args.kwargs["session"].status, "submitted")

    def test_save_answers_submit_and_fetch_result(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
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
        self.assertEqual(result["session"]["standardDurationMinutes"], 180)
        self.assertEqual(result["session"]["roundNo"], 1)
        self.assertEqual(result["session"]["durationSource"], "dynamic_v2")
        self.assertEqual(result["session"]["durationVersion"], "v2")
        self.assertIn("reasonSummary", result["session"]["durationSnapshot"])
        self.assertEqual(
            result["summary"]["subjectivePendingCount"]
            + result["summary"]["subjectiveFailedCount"]
            + result["summary"]["subjectiveGradedCount"],
            1,
        )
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
        self.assertEqual(history_response.json()["items"][0]["standardDurationMinutes"], 180)
        self.assertEqual(history_response.json()["items"][0]["roundNo"], 1)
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

    def test_history_and_landing_requeue_unfinished_subjective_grading(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit",
                headers=headers,
            )
        self.assertEqual(submit_response.status_code, 200)

        with patch("app.services.exams.queries.queue_subjective_grading_for_session", return_value=True) as queue_mock:
            history_response = self.client.get(f"{settings.api_v1_prefix}/exams/history", headers=headers)
        self.assertEqual(history_response.status_code, 200)
        queue_mock.assert_called_once_with(session_id)
        self.assertEqual(history_response.json()["items"][0]["subjectivePendingCount"], 1)

        with patch("app.services.exams.queries.queue_subjective_grading_for_session", return_value=True) as queue_mock:
            landing_response = self.client.get(f"{settings.api_v1_prefix}/exams/landing", headers=headers)
        self.assertEqual(landing_response.status_code, 200)
        queue_mock.assert_called_once_with(session_id)
        self.assertEqual(landing_response.json()["historyItems"][0]["subjectivePendingCount"], 1)

    def test_latest_answer_overwrites_previous_save_before_submit(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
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

    def test_subjective_image_upload_persists_attachment_and_exposes_it_in_payloads(self) -> None:
        headers = self._register_and_get_auth_headers()
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        with patch("app.services.subjective_grading_service.call_subjective_ocr_model") as mock_ocr:
            upload_response = self.client.post(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41/image",
                files={"file": ("answer.png", b"\x89PNG\r\n\x1a\nmock", "image/png")},
                headers=headers,
            )

        self.assertEqual(upload_response.status_code, 200)
        mock_ocr.assert_not_called()
        upload_payload = upload_response.json()
        self.assertTrue(upload_payload["attachment"]["url"])
        self.assertEqual(upload_payload["answer"]["subjectiveAnswerMode"], "image")
        self.assertEqual(upload_payload["answer"]["subjectiveOcrStatus"], "pending")

        detail_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/{session_id}", headers=headers)
        self.assertEqual(detail_response.status_code, 200)
        subjective_answer = next(
            item for item in detail_response.json()["answers"] if item["questionUid"] == "q_exam_subjective_41"
        )
        self.assertEqual(subjective_answer["subjectiveAnswerAttachment"]["url"], upload_payload["attachment"]["url"])
        self.assertEqual(subjective_answer["subjectiveAnswerMode"], "image")

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        with patch("app.services.exam_review_service.queue_subjective_grading_for_session", return_value=True):
            result_response = self.client.get(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/result", headers=headers)
        self.assertEqual(result_response.status_code, 200)
        self.assertEqual(
            result_response.json()["subjectiveItems"][0]["subjectiveAnswerAttachment"]["url"],
            upload_payload["attachment"]["url"],
        )
        self.assertEqual(result_response.json()["subjectiveItems"][0]["subjectiveAnswerMode"], "image")

        with patch("app.services.exam_review_service.queue_subjective_grading_for_session", return_value=True):
            review_response = self.client.get(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review?scope=all",
                headers=headers,
            )
        self.assertEqual(review_response.status_code, 200)
        review_subjective = next(
            item for item in review_response.json()["items"] if item["answerType"] == "structured_text"
        )
        self.assertEqual(review_subjective["subjectiveAnswerAttachment"]["url"], upload_payload["attachment"]["url"])
        self.assertEqual(review_subjective["subjectiveAnswerMode"], "image")

    def test_subjective_image_upload_rejects_choice_questions(self) -> None:
        headers = self._register_and_get_auth_headers()
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        session_id = create_response.json()["session"]["id"]

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_choice_1/image",
            files={"file": ("answer.png", b"\x89PNG\r\n\x1a\nmock", "image/png")},
            headers=headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("只有主观题支持上传作答图", response.json()["detail"])

    def test_subjective_image_upload_rejects_invalid_files(self) -> None:
        headers = self._register_and_get_auth_headers()
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        session_id = create_response.json()["session"]["id"]

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41/image",
            files={"file": ("answer.txt", b"not-an-image", "text/plain")},
            headers=headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("仅支持 PNG、JPG、WebP、GIF 图片", response.json()["detail"])

    def test_subjective_image_upload_does_not_require_ocr_service_configuration(self) -> None:
        headers = self._register_and_get_auth_headers()
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        session_id = create_response.json()["session"]["id"]
        settings.subjective_ocr_api_key = ""

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41/image",
            files={"file": ("answer.png", b"\x89PNG\r\n\x1a\nmock", "image/png")},
            headers=headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["attachment"]["url"])

    def test_subjective_image_upload_uses_detected_image_content_type_for_attachment(self) -> None:
        headers = self._register_and_get_auth_headers()
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        session_id = create_response.json()["session"]["id"]

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41/image",
            files={"file": ("answer.png", b"\x89PNG\r\n\x1a\nmock", "application/octet-stream")},
            headers=headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["attachment"]["contentType"], "image/png")

    def test_subjective_image_upload_is_blocked_after_submit(self) -> None:
        headers = self._register_and_get_auth_headers()
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        session_id = create_response.json()["session"]["id"]

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41/image",
            files={"file": ("answer.png", b"\x89PNG\r\n\x1a\nmock", "image/png")},
            headers=headers,
        )
        self.assertEqual(response.status_code, 409)
        self.assertIn("考试已结束", response.json()["detail"])

    def test_subjective_image_upload_overwrites_previous_attachment_file(self) -> None:
        headers = self._register_and_get_auth_headers()
        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        session_id = create_response.json()["session"]["id"]

        first_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41/image",
            files={"file": ("first.png", b"\x89PNG\r\n\x1a\nfirst", "image/png")},
            headers=headers,
        )
        self.assertEqual(first_response.status_code, 200)
        first_filename = first_response.json()["attachment"]["filename"]
        first_path = Path(self.temp_upload_dir.name) / settings.exam_subjective_upload_dir / first_filename
        self.assertTrue(first_path.exists())

        second_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41/image",
            files={"file": ("second.png", b"\x89PNG\r\n\x1a\nsecond", "image/png")},
            headers=headers,
        )
        self.assertEqual(second_response.status_code, 200)
        second_filename = second_response.json()["attachment"]["filename"]
        second_path = Path(self.temp_upload_dir.name) / settings.exam_subjective_upload_dir / second_filename
        self.assertNotEqual(first_filename, second_filename)
        self.assertFalse(first_path.exists())
        self.assertTrue(second_path.exists())

    def test_image_mode_grading_worker_ocrs_saved_image_before_grading(self) -> None:
        headers = self._register_and_get_auth_headers()
        with self.SessionLocal() as db:
            question = db.scalar(select(Question).where(Question.question_uid == "q_exam_subjective_41"))
            self.assertIsNotNone(question)
            question.grading_rubric = {
                "status": "published",
                "totalScore": 15,
                "subQuestions": [
                    {
                        "label": "(1)",
                        "prompt": "说明关键步骤",
                        "questionType": "reasoning",
                        "maxScore": 15,
                        "scoringPoints": [{"title": "关键步骤", "maxScore": 15}],
                    }
                ],
            }
            question.score = 15
            db.add(question)
            db.commit()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        upload_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41/image",
            files={"file": ("answer.png", b"\x89PNG\r\n\x1a\nmock", "application/octet-stream")},
            headers=headers,
        )
        self.assertEqual(upload_response.status_code, 200)

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        grading_payload = {
            "parsed": {
                "totalScore": 15,
                "overallFeedback": "判分完成",
                "strengths": [],
                "missingPoints": [],
                "subQuestionResults": [
                    {
                        "label": "(1)",
                        "awardedScore": 15,
                        "summary": "命中要点",
                        "evidenceQuote": "OCR 后的作答文本",
                        "missingPoints": [],
                        "resultEvaluation": {"matched": False, "matchedAnswer": "", "reason": ""},
                        "scoringPointResults": [
                            {
                                "title": "关键步骤",
                                "awardedScore": 15,
                                "reason": "回答完整",
                                "evidenceQuote": "OCR 后的作答文本",
                            }
                        ],
                    }
                ],
            },
        }

        with (
            patch("app.services.subjective_grading_service.call_subjective_ocr_model") as mock_ocr,
            patch("app.services.subjective_grading_service.call_subjective_grading_model", return_value=grading_payload) as mock_grade,
            patch("app.services.subjective_grading_service.publish_exam_session_event", return_value=None),
        ):
            mock_ocr.return_value = {"recognizedText": "OCR 后的作答文本", "warnings": ["第1行较模糊"]}
            run_subjective_grading_for_session(session_id)

        self.assertEqual(mock_ocr.call_args.kwargs["mime_type"], "image/png")
        self.assertEqual(mock_grade.call_args.kwargs["answer_text"], "OCR 后的作答文本")
        with self.SessionLocal() as db:
            answer = db.scalar(
                select(ExamSessionAnswer).where(
                    ExamSessionAnswer.session_id == session_id,
                    ExamSessionAnswer.question_uid == "q_exam_subjective_41",
                )
            )
            self.assertIsNotNone(answer)
            self.assertEqual(answer.subjective_answer_mode, "image")
            self.assertEqual(answer.subjective_ocr_status, "completed")
            self.assertEqual(answer.subjective_ocr_text, "OCR 后的作答文本")
            self.assertEqual(answer.subjective_ocr_warnings, ["第1行较模糊"])
            self.assertEqual(answer.subjective_grading_status, "graded")
            self.assertEqual(answer.score_awarded, 15)

    def test_image_mode_ocr_failure_can_retry_same_attachment(self) -> None:
        headers = self._register_and_get_auth_headers()
        with self.SessionLocal() as db:
            question = db.scalar(select(Question).where(Question.question_uid == "q_exam_subjective_41"))
            self.assertIsNotNone(question)
            question.grading_rubric = {
                "status": "published",
                "totalScore": 15,
                "subQuestions": [{"label": "(1)", "prompt": "说明关键步骤", "questionType": "reasoning", "maxScore": 15}],
            }
            question.score = 15
            db.add(question)
            db.commit()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        upload_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41/image",
            files={"file": ("answer.png", b"\x89PNG\r\n\x1a\nmock", "image/png")},
            headers=headers,
        )
        self.assertEqual(upload_response.status_code, 200)
        attachment_url = upload_response.json()["attachment"]["url"]

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        with (
            patch("app.services.subjective_grading_service.call_subjective_ocr_model", side_effect=RuntimeError("OCR boom")),
            patch("app.services.subjective_grading_service.publish_exam_session_event", return_value=None),
        ):
            run_subjective_grading_for_session(session_id)

        with self.SessionLocal() as db:
            answer = db.scalar(
                select(ExamSessionAnswer).where(
                    ExamSessionAnswer.session_id == session_id,
                    ExamSessionAnswer.question_uid == "q_exam_subjective_41",
                )
            )
            self.assertIsNotNone(answer)
            self.assertEqual(answer.subjective_ocr_status, "failed")
            self.assertEqual(answer.subjective_grading_status, "failed")
            self.assertEqual(answer.subjective_answer_attachment["url"], attachment_url)

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            retry_response = self.client.post(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41/ocr/retry",
                headers=headers,
            )

        self.assertEqual(retry_response.status_code, 200)
        self.assertTrue(retry_response.json()["queued"])
        self.assertEqual(retry_response.json()["answer"]["subjectiveAnswerMode"], "image")
        self.assertEqual(retry_response.json()["answer"]["subjectiveOcrStatus"], "pending")
        self.assertEqual(retry_response.json()["answer"]["subjectiveAnswerAttachment"]["url"], attachment_url)

    def test_unexpected_subjective_grading_error_marks_answer_failed_instead_of_staying_pending(self) -> None:
        headers = self._register_and_get_auth_headers()
        with self.SessionLocal() as db:
            question = db.scalar(select(Question).where(Question.question_uid == "q_exam_subjective_41"))
            self.assertIsNotNone(question)
            question.grading_rubric = {
                "status": "published",
                "totalScore": 15,
                "subQuestions": [
                    {
                        "label": "(1)",
                        "prompt": "说明关键步骤",
                        "questionType": "reasoning",
                        "maxScore": 15,
                        "scoringPoints": [{"title": "关键步骤", "maxScore": 15}],
                    }
                ],
            }
            question.score = 15
            db.add(question)
            db.commit()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        with (
            patch(
                "app.services.subjective_grading_service.build_empty_subjective_grading_contract",
                side_effect=RuntimeError("metadata lock"),
            ),
            patch("app.services.subjective_grading_service.publish_exam_session_event", return_value=None),
        ):
            run_subjective_grading_for_session(session_id)

        with self.SessionLocal() as db:
            answer = db.scalar(
                select(ExamSessionAnswer).where(
                    ExamSessionAnswer.session_id == session_id,
                    ExamSessionAnswer.question_uid == "q_exam_subjective_41",
                )
            )
            self.assertIsNotNone(answer)
            self.assertEqual(answer.subjective_grading_status, "failed")
            self.assertEqual(answer.subjective_grading_summary, "主观题自动判分失败，请稍后重试。")
            self.assertIn("metadata lock", answer.subjective_grading_error)

    def test_expired_session_is_closed_before_current_and_history_are_returned(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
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

        landing_response = self.client.get(f"{settings.api_v1_prefix}/exams/landing", headers=headers)
        self.assertEqual(landing_response.status_code, 200)
        landing_payload = landing_response.json()
        self.assertIsNone(landing_payload["currentSession"])
        self.assertEqual(landing_payload["historyItems"][0]["id"], session_id)
        self.assertEqual(landing_payload["historyItems"][0]["status"], "expired")

    def test_same_year_new_session_is_blocked_while_subjective_grading_is_pending(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        blocked_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(blocked_response.status_code, 409)
        self.assertIn("主观题仍在批改中", blocked_response.json()["detail"]["message"])
        self.assertEqual(blocked_response.json()["detail"]["reason"], "view_result")

    def test_same_year_new_session_is_blocked_until_review_finishes(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        save_choice_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_2024_choice_1",
            json={"selectedOption": "A", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_choice_response.status_code, 200)

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        blocked_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024},
            headers=headers,
        )
        self.assertEqual(blocked_response.status_code, 409)
        self.assertIn("请先完成复盘后再开始下一轮", blocked_response.json()["detail"]["message"])
        self.assertEqual(blocked_response.json()["detail"]["reason"], "review_required")

    def test_396_essay_subjective_grading_flow_updates_final_score(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"examCode": "396", "mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_payload = create_response.json()
        session_id = session_payload["session"]["id"]
        self.assertEqual(session_payload["session"]["examCode"], "396")
        self.assertEqual(len(session_payload["items"]), 1)
        self.assertEqual(session_payload["items"][0]["questionType"], "essay")
        self.assertEqual(session_payload["items"][0]["section"], "writing")

        save_subjective_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_396_essay_31",
            params={"examCode": "396"},
            json={"selectedOption": "", "subjectiveAnswer": "这是 396 写作题作答。", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_subjective_response.status_code, 200)
        self.assertEqual(save_subjective_response.json()["answer"]["subjectiveAnswer"], "这是 396 写作题作答。")

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit",
                params={"examCode": "396"},
                headers=headers,
            )
        self.assertEqual(submit_response.status_code, 200)

        grading_payload = {
            "parsed": {
                "totalScore": 18,
                "overallFeedback": "立意明确，结构完整。",
                "strengths": ["中心观点明确"],
                "missingPoints": ["可以再补充一层论据"],
                "subQuestionResults": [
                    {
                        "label": "审题立意",
                        "awardedScore": 5,
                        "summary": "观点明确且切题。",
                        "evidenceQuote": "这是 396 写作题作答。",
                        "missingPoints": [],
                        "resultEvaluation": {"matched": False, "matchedAnswer": "", "reason": ""},
                        "scoringPointResults": [
                            {
                                "title": "中心观点",
                                "awardedScore": 5,
                                "reason": "观点清晰",
                                "evidenceQuote": "这是 396 写作题作答。",
                            }
                        ],
                    },
                    {
                        "label": "结构组织",
                        "awardedScore": 5,
                        "summary": "结构完整，层次清楚。",
                        "evidenceQuote": "这是 396 写作题作答。",
                        "missingPoints": [],
                        "resultEvaluation": {"matched": False, "matchedAnswer": "", "reason": ""},
                        "scoringPointResults": [
                            {
                                "title": "论证结构",
                                "awardedScore": 5,
                                "reason": "结构完整",
                                "evidenceQuote": "这是 396 写作题作答。",
                            }
                        ],
                    },
                    {
                        "label": "论证内容",
                        "awardedScore": 6,
                        "summary": "论证和结构基本完整。",
                        "evidenceQuote": "这是 396 写作题作答。",
                        "missingPoints": ["论据可再展开"],
                        "resultEvaluation": {"matched": False, "matchedAnswer": "", "reason": ""},
                        "scoringPointResults": [
                            {
                                "title": "论据展开",
                                "awardedScore": 6,
                                "reason": "结构完整",
                                "evidenceQuote": "这是 396 写作题作答。",
                            }
                        ],
                    },
                    {
                        "label": "语言表达",
                        "awardedScore": 2,
                        "summary": "语言表达基本通顺。",
                        "evidenceQuote": "这是 396 写作题作答。",
                        "missingPoints": [],
                        "resultEvaluation": {"matched": False, "matchedAnswer": "", "reason": ""},
                        "scoringPointResults": [
                            {
                                "title": "表达与衔接",
                                "awardedScore": 2,
                                "reason": "表达基本通顺",
                                "evidenceQuote": "这是 396 写作题作答。",
                            },
                        ],
                    },
                ],
            },
        }

        with (
            patch("app.services.subjective_grading_service.call_subjective_grading_model", return_value=grading_payload),
            patch("app.services.subjective_grading_service.publish_exam_session_event", return_value=None),
        ):
            run_subjective_grading_for_session(session_id)

        result_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/result",
            params={"examCode": "396"},
            headers=headers,
        )
        self.assertEqual(result_response.status_code, 200)
        result_payload = result_response.json()
        self.assertTrue(result_payload["session"]["finalScoreReady"])
        self.assertEqual(result_payload["session"]["finalTotalScore"], 18)
        self.assertEqual(result_payload["session"]["finalTotalPossible"], 20)
        self.assertEqual(result_payload["session"]["subjectiveAwardedScore"], 18)
        self.assertEqual(result_payload["summary"]["subjectiveGradedCount"], 1)
        self.assertEqual(result_payload["subjectiveItems"][0]["questionType"], "essay")
        self.assertEqual(result_payload["subjectiveItems"][0]["section"], "writing")
        self.assertEqual(result_payload["subjectiveItems"][0]["scoreAwarded"], 18)
        self.assertEqual(result_payload["subjectiveItems"][0]["gradingStatus"], "graded")
        self.assertEqual(result_payload["subjectiveItems"][0]["gradingResult"]["totalScore"], 18)

        with self.SessionLocal() as db:
            answer = db.scalar(
                select(ExamSessionAnswer).where(
                    ExamSessionAnswer.session_id == session_id,
                    ExamSessionAnswer.question_uid == "q_exam_396_essay_31",
                )
            )
            self.assertIsNotNone(answer)
            self.assertEqual(answer.subjective_grading_status, "graded")
            self.assertEqual(answer.score_awarded, 18)

    def test_333_session_uses_actual_question_scores_and_review_labels(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"examCode": "333", "mode": "year_full", "year": 2026},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_payload = create_response.json()
        session_id = session_payload["session"]["id"]
        self.assertEqual(session_payload["session"]["examCode"], "333")
        self.assertEqual(session_payload["session"]["durationMinutes"], 180)
        self.assertEqual(len(session_payload["items"]), 2)
        self.assertEqual(session_payload["items"][0]["sectionLabel"], "教育学原理")
        self.assertEqual(session_payload["items"][1]["questionType"], "comprehensive")

        save_choice_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_333_choice_1",
            params={"examCode": "333"},
            json={"selectedOption": "A", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_choice_response.status_code, 200)

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit",
                params={"examCode": "333"},
                headers=headers,
            )
        self.assertEqual(submit_response.status_code, 200)

        with patch("app.services.subjective_grading_service.publish_exam_session_event", return_value=None):
            run_subjective_grading_for_session(session_id)

        result_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/result",
            params={"examCode": "333"},
            headers=headers,
        )
        self.assertEqual(result_response.status_code, 200)
        result_payload = result_response.json()
        self.assertTrue(result_payload["session"]["finalScoreReady"])
        self.assertEqual(result_payload["session"]["objectiveTotalScore"], 5)
        self.assertEqual(result_payload["session"]["subjectiveTotalScore"], 30)
        self.assertEqual(result_payload["session"]["finalTotalPossible"], 35)
        self.assertEqual(result_payload["session"]["finalTotalScore"], 0)
        self.assertEqual(result_payload["summary"]["reviewableCount"], 2)
        self.assertEqual(result_payload["objectiveItems"][0]["sectionLabel"], "教育学原理")
        self.assertEqual(result_payload["subjectiveItems"][0]["sectionLabel"], "教育学原理")
        self.assertEqual(result_payload["subjectiveItems"][0]["rubricTemplateKey"], "subjective_rubric")
        self.assertEqual(result_payload["subjectiveItems"][0]["gradingStatus"], "graded")

        review_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review?scope=reviewable",
            params={"examCode": "333"},
            headers=headers,
        )
        self.assertEqual(review_response.status_code, 200)
        review_payload = review_response.json()
        self.assertEqual([item["questionUid"] for item in review_payload["items"]], ["q_exam_333_choice_1", "q_exam_333_subjective_31"])
        self.assertEqual(review_payload["items"][0]["sectionLabel"], "教育学原理")
        self.assertEqual(review_payload["items"][1]["sectionLabel"], "教育学原理")
        self.assertEqual(review_payload["items"][1]["questionType"], "comprehensive")

    def test_301_public_exam_flow_uses_math_sections_and_scores(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"examCode": "301", "mode": "year_full", "year": 2026},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_payload = create_response.json()
        session_id = session_payload["session"]["id"]
        self.assertEqual(session_payload["session"]["examCode"], "301")
        self.assertEqual(session_payload["session"]["durationMinutes"], 180)
        self.assertEqual(len(session_payload["items"]), 3)
        self.assertEqual(session_payload["items"][0]["sectionLabel"], "高等数学")
        self.assertEqual(session_payload["items"][1]["sectionLabel"], "线性代数")
        self.assertEqual(session_payload["items"][2]["questionType"], "comprehensive")

        save_choice_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_301_choice_1",
            params={"examCode": "301"},
            json={"selectedOption": "B", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_choice_response.status_code, 200)

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(
                f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit",
                params={"examCode": "301"},
                headers=headers,
            )
        self.assertEqual(submit_response.status_code, 200)

        with patch("app.services.subjective_grading_service.publish_exam_session_event", return_value=None):
            run_subjective_grading_for_session(session_id)

        result_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/result",
            params={"examCode": "301"},
            headers=headers,
        )
        self.assertEqual(result_response.status_code, 200)
        result_payload = result_response.json()
        self.assertTrue(result_payload["session"]["finalScoreReady"])
        self.assertEqual(result_payload["session"]["objectiveTotalScore"], 10)
        self.assertEqual(result_payload["session"]["subjectiveTotalScore"], 15)
        self.assertEqual(result_payload["session"]["finalTotalPossible"], 25)
        self.assertEqual(result_payload["objectiveItems"][0]["sectionLabel"], "高等数学")
        self.assertEqual(result_payload["subjectiveItems"][0]["sectionLabel"], "高等数学")
        self.assertEqual(result_payload["subjectiveItems"][0]["rubricTemplateKey"], "subjective_rubric")
        self.assertEqual(result_payload["subjectiveItems"][0]["gradingStatus"], "graded")

        review_response = self.client.get(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/review?scope=reviewable",
            params={"examCode": "301"},
            headers=headers,
        )
        self.assertEqual(review_response.status_code, 200)
        review_payload = review_response.json()
        self.assertEqual(
            [item["questionUid"] for item in review_payload["items"]],
            ["q_exam_301_choice_2", "q_exam_301_subjective_21"],
        )
        self.assertEqual(review_payload["items"][0]["sectionLabel"], "线性代数")
        self.assertEqual(review_payload["items"][1]["sectionLabel"], "高等数学")
        self.assertEqual(review_payload["items"][1]["questionType"], "comprehensive")

    def test_subjective_grading_worker_ignores_deleted_account_mid_grading(self) -> None:
        headers = self._register_and_get_auth_headers()

        with self.SessionLocal() as db:
            question = db.scalar(select(Question).where(Question.question_uid == "q_exam_subjective_41"))
            self.assertIsNotNone(question)
            question.grading_rubric = {
                "status": "published",
                "totalScore": 15,
                "subQuestions": [
                    {
                        "label": "(1)",
                        "prompt": "说明关键步骤",
                        "questionType": "reasoning",
                        "maxScore": 15,
                        "scoringPoints": [
                            {
                                "title": "关键步骤",
                                "maxScore": 15,
                                "description": "答出关键步骤即可得分",
                            }
                        ],
                    }
                ],
            }
            question.score = 15
            db.add(question)
            db.commit()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        save_subjective_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_subjective_41",
            json={"selectedOption": "", "subjectiveAnswer": "这是用于并发删除测试的主观题答案", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_subjective_response.status_code, 200)

        with patch("app.services.exams.answers.queue_subjective_grading_for_session", return_value=True):
            submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        def delete_user_during_grading(*_args, **_kwargs) -> tuple[dict, dict]:
            with self.SessionLocal() as db:
                user = db.scalar(select(User).where(User.account == "exam_user"))
                self.assertIsNotNone(user)
                db.delete(user)
                db.commit()
            return {"awardedScore": 15, "summary": "判分完成"}, {}

        with (
            patch("app.services.subjective_grading_service.SessionLocal", self.SessionLocal),
            patch("app.services.scoring_orchestrator.score_question_answer", side_effect=delete_user_during_grading),
            patch("app.services.subjective_grading_service.publish_exam_session_event", return_value=None),
        ):
            run_subjective_grading_for_session(session_id)

        with self.SessionLocal() as db:
            self.assertIsNone(db.scalar(select(User).where(User.account == "exam_user")))
            self.assertIsNone(db.scalar(select(ExamSession).where(ExamSession.id == session_id)))

    def test_same_year_new_session_is_allowed_after_review(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        save_choice_response = self.client.put(
            f"{settings.api_v1_prefix}/exams/sessions/{session_id}/answers/q_exam_2024_choice_1",
            json={"selectedOption": "A", "subjectiveAnswer": "", "isMarked": False},
            headers=headers,
        )
        self.assertEqual(save_choice_response.status_code, 200)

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
            json={"mode": "year_full", "year": 2024},
            headers=headers,
        )
        self.assertEqual(allowed_response.status_code, 200)
        self.assertEqual(allowed_response.json()["session"]["year"], 2024)
        self.assertEqual(allowed_response.json()["session"]["durationMinutes"], 157)
        self.assertEqual(allowed_response.json()["session"]["roundNo"], 2)
        self.assertEqual(allowed_response.json()["session"]["durationSnapshot"]["recommendedDurationMinutes"], 157)
        self.assertEqual(allowed_response.json()["session"]["durationSnapshot"]["performanceFactor"], 0.95)
        self.assertEqual(allowed_response.json()["session"]["durationSnapshot"]["performanceLevel"], "strong")

    def test_low_completion_rate_uses_weak_performance_factor(self) -> None:
        headers = self._register_and_get_auth_headers()
        with self.SessionLocal() as db:
            user_id = db.scalar(select(User.id).where(User.account == "exam_user"))
        self.assertIsNotNone(user_id)
        self._seed_reviewed_finished_session(user_id=int(user_id), year=2024, completion_rate=60.0, final_accuracy=88.0)

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["session"]["durationMinutes"], 174)
        self.assertTrue(response.json()["session"]["durationSnapshot"]["protectionTriggered"])
        self.assertEqual(response.json()["session"]["durationSnapshot"]["performanceFactor"], 1.05)
        self.assertEqual(response.json()["session"]["durationSnapshot"]["performanceLevel"], "weak")

    def test_low_final_accuracy_uses_weak_performance_factor(self) -> None:
        headers = self._register_and_get_auth_headers()
        with self.SessionLocal() as db:
            user_id = db.scalar(select(User.id).where(User.account == "exam_user"))
        self.assertIsNotNone(user_id)
        self._seed_reviewed_finished_session(user_id=int(user_id), year=2025, completion_rate=95.0, final_accuracy=59.0)

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["session"]["durationMinutes"], 174)
        self.assertTrue(response.json()["session"]["durationSnapshot"]["protectionTriggered"])
        self.assertEqual(response.json()["session"]["durationSnapshot"]["performanceFactor"], 1.05)
        self.assertEqual(response.json()["session"]["durationSnapshot"]["performanceLevel"], "weak")

    def test_high_accuracy_but_sub_strong_completion_uses_neutral_factor(self) -> None:
        headers = self._register_and_get_auth_headers()
        with self.SessionLocal() as db:
            user_id = db.scalar(select(User.id).where(User.account == "exam_user"))
        self.assertIsNotNone(user_id)
        self._seed_reviewed_finished_session(user_id=int(user_id), year=2025, completion_rate=90.0, final_accuracy=88.0)

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["session"]["durationMinutes"], 166)
        self.assertFalse(response.json()["session"]["durationSnapshot"]["protectionTriggered"])
        self.assertEqual(response.json()["session"]["durationSnapshot"]["performanceFactor"], 1.0)
        self.assertEqual(response.json()["session"]["durationSnapshot"]["performanceLevel"], "neutral")

    def test_recent_metrics_use_latest_three_finished_sessions(self) -> None:
        headers = self._register_and_get_auth_headers()
        with self.SessionLocal() as db:
            user_id = db.scalar(select(User.id).where(User.account == "exam_user"))
        self.assertIsNotNone(user_id)

        self._seed_reviewed_finished_session(
            user_id=int(user_id),
            year=2025,
            completion_rate=88.0,
            final_accuracy=78.0,
            round_no=1,
            started_at=datetime(2026, 4, 1, 9, 0, tzinfo=UTC),
            submitted_minutes=90,
            speed_ratio=0.5,
        )
        self._seed_reviewed_finished_session(
            user_id=int(user_id),
            year=2025,
            completion_rate=92.0,
            final_accuracy=81.0,
            round_no=2,
            started_at=datetime(2026, 4, 2, 9, 0, tzinfo=UTC),
            submitted_minutes=120,
            speed_ratio=0.67,
        )
        self._seed_reviewed_finished_session(
            user_id=int(user_id),
            year=2025,
            completion_rate=95.0,
            final_accuracy=80.0,
            round_no=3,
            started_at=datetime(2026, 4, 3, 9, 0, tzinfo=UTC),
            submitted_minutes=150,
            speed_ratio=0.83,
        )

        response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        snapshot = response.json()["session"]["durationSnapshot"]
        self.assertEqual(response.json()["session"]["durationMinutes"], 140)
        self.assertEqual(snapshot["roundNo"], 4)
        self.assertEqual(snapshot["recentMetrics"]["averageUsedMinutes"], 120.0)
        self.assertEqual(snapshot["recentMetrics"]["sampleSize"], 3)
        self.assertEqual(snapshot["basedOnMetrics"]["usedMinutes"], 150)
        self.assertEqual(snapshot["performanceFactor"], 1.0)

    def test_other_year_can_still_start_when_previous_year_is_pending_review(self) -> None:
        headers = self._register_and_get_auth_headers()

        create_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2024},
            headers=headers,
        )
        self.assertEqual(create_response.status_code, 200)
        session_id = create_response.json()["session"]["id"]

        submit_response = self.client.post(f"{settings.api_v1_prefix}/exams/sessions/{session_id}/submit", headers=headers)
        self.assertEqual(submit_response.status_code, 200)

        other_year_response = self.client.post(
            f"{settings.api_v1_prefix}/exams/sessions",
            json={"mode": "year_full", "year": 2025},
            headers=headers,
        )
        self.assertEqual(other_year_response.status_code, 200)
        self.assertEqual(other_year_response.json()["session"]["year"], 2025)


if __name__ == "__main__":
    unittest.main()
