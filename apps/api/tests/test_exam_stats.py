import os
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.models import ExamSession, User

TEST_EXAM_CODE = "408"


class ExamStatsApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="exam-stats-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        Base.metadata.create_all(bind=self.engine)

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

    def _register_and_get_auth_headers(self, account: str = "exam_stats_user") -> dict[str, str]:
        response = self.client.post(
            f"{settings.api_v1_prefix}/auth/register",
            json={
                "account": account,
                "password": "exam123456",
                "name": "考试统计用户",
            },
        )
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        with self.SessionLocal() as db:
            user_id = db.scalar(select(User.id).where(User.account == account))
        return {"Authorization": f"Bearer {token}"}, user_id

    def _seed_sessions(self, user_id: int) -> None:
        base_time = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        active_time = datetime.now(UTC)
        with self.SessionLocal() as db:
            db.add_all(
                [
                    ExamSession(
                        user_id=user_id,
                        exam_code=TEST_EXAM_CODE,
                        mode="year_full",
                        year=2025,
                        status="submitted",
                        duration_minutes=180,
                        standard_duration_minutes=180,
                        round_no=1,
                        duration_source="dynamic_v2",
                        duration_version="v2",
                        duration_snapshot={"recommendedDurationMinutes": 180, "roundNo": 1},
                        completion_rate_snapshot=100.0,
                        final_accuracy_snapshot=100.0,
                        speed_ratio_snapshot=0.67,
                        started_at=base_time,
                        expires_at=base_time + timedelta(minutes=180),
                        submitted_at=base_time + timedelta(minutes=120),
                        reviewed_at=base_time + timedelta(minutes=140),
                        objective_score=4,
                        objective_total_score=4,
                    ),
                    ExamSession(
                        user_id=user_id,
                        exam_code=TEST_EXAM_CODE,
                        mode="year_full",
                        year=2025,
                        status="expired",
                        duration_minutes=180,
                        standard_duration_minutes=180,
                        round_no=2,
                        duration_source="dynamic_v2",
                        duration_version="v2",
                        duration_snapshot={"recommendedDurationMinutes": 166, "roundNo": 2},
                        completion_rate_snapshot=75.0,
                        final_accuracy_snapshot=50.0,
                        speed_ratio_snapshot=1.0,
                        started_at=base_time + timedelta(days=1),
                        expires_at=base_time + timedelta(days=1, minutes=180),
                        submitted_at=base_time + timedelta(days=1, minutes=180),
                        reviewed_at=base_time + timedelta(days=1, minutes=190),
                        objective_score=2,
                        objective_total_score=4,
                    ),
                    ExamSession(
                        user_id=user_id,
                        exam_code=TEST_EXAM_CODE,
                        mode="year_full",
                        year=2024,
                        status="submitted",
                        duration_minutes=180,
                        standard_duration_minutes=180,
                        round_no=1,
                        duration_source="dynamic_v2",
                        duration_version="v2",
                        duration_snapshot={"recommendedDurationMinutes": 180, "roundNo": 1},
                        completion_rate_snapshot=100.0,
                        final_accuracy_snapshot=75.0,
                        speed_ratio_snapshot=0.56,
                        started_at=base_time + timedelta(days=2),
                        expires_at=base_time + timedelta(days=2, minutes=180),
                        submitted_at=base_time + timedelta(days=2, minutes=100),
                        reviewed_at=base_time + timedelta(days=2, minutes=130),
                        objective_score=3,
                        objective_total_score=4,
                    ),
                    ExamSession(
                        user_id=user_id,
                        exam_code=TEST_EXAM_CODE,
                        mode="year_full",
                        year=2023,
                        status="in_progress",
                        duration_minutes=180,
                        started_at=active_time,
                        expires_at=active_time + timedelta(minutes=180),
                        submitted_at=None,
                        objective_score=1,
                        objective_total_score=4,
                    ),
                ]
            )
            db.commit()

    def _seed_stale_in_progress_session(self, user_id: int, year: int = 2023) -> None:
        stale_started_at = datetime.now(UTC) - timedelta(hours=4)
        with self.SessionLocal() as db:
            db.add(
                ExamSession(
                    user_id=user_id,
                    exam_code=TEST_EXAM_CODE,
                    mode="year_full",
                    year=year,
                    status="in_progress",
                    duration_minutes=180,
                    standard_duration_minutes=180,
                    round_no=1,
                    duration_source="dynamic_v2",
                    duration_version="v2",
                    duration_snapshot={"recommendedDurationMinutes": 180, "roundNo": 1},
                    started_at=stale_started_at,
                    expires_at=stale_started_at + timedelta(minutes=180),
                    submitted_at=None,
                    objective_score=0,
                    objective_total_score=4,
                )
            )
            db.commit()

    def test_yearly_stats_returns_empty_payload_for_new_user(self) -> None:
        headers, _user_id = self._register_and_get_auth_headers("exam_stats_empty_user")

        response = self.client.get(f"{settings.api_v1_prefix}/exams/stats/yearly?examCode={TEST_EXAM_CODE}", headers=headers)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["overall"]["endedSessionCount"], 0)
        self.assertEqual(payload["years"], [])
        self.assertEqual(payload["trend"], [])

    def test_yearly_stats_groups_scores_by_year(self) -> None:
        headers, user_id = self._register_and_get_auth_headers("exam_stats_seed_user")
        self._seed_sessions(user_id)

        response = self.client.get(f"{settings.api_v1_prefix}/exams/stats/yearly?examCode={TEST_EXAM_CODE}", headers=headers)
        self.assertEqual(response.status_code, 200)

        payload = response.json()
        overall = payload["overall"]
        self.assertEqual(overall["endedSessionCount"], 3)
        self.assertEqual(overall["submittedSessionCount"], 2)
        self.assertEqual(overall["expiredSessionCount"], 1)
        self.assertEqual(overall["averageObjectiveScore"], 3.0)
        self.assertEqual(overall["averageObjectiveAccuracy"], 75.0)
        self.assertEqual(overall["averageDurationMinutes"], 133.3)
        self.assertEqual(overall["bestObjectiveScore"], 4)
        self.assertEqual(overall["bestObjectiveTotalScore"], 4)
        self.assertEqual(overall["bestYear"], 2025)
        self.assertEqual(overall["latestObjectiveScore"], 3)
        self.assertEqual(overall["latestObjectiveTotalScore"], 4)
        self.assertEqual(overall["latestYear"], 2024)
        self.assertEqual(overall["latestUsedMinutes"], 100)
        self.assertEqual(overall["recentTrendDelta"], 1.0)

        years = payload["years"]
        self.assertEqual(len(years), 2)
        self.assertEqual(years[0]["year"], 2025)
        self.assertEqual(years[0]["attemptCount"], 2)
        self.assertEqual(years[0]["submittedCount"], 1)
        self.assertEqual(years[0]["expiredCount"], 1)
        self.assertEqual(years[0]["averageObjectiveScore"], 3.0)
        self.assertEqual(years[0]["averageObjectiveAccuracy"], 75.0)
        self.assertEqual(years[0]["bestObjectiveScore"], 4)
        self.assertEqual(years[0]["latestObjectiveScore"], 2)
        self.assertEqual(years[0]["latestObjectiveTotalScore"], 4)
        self.assertEqual(years[0]["latestStatus"], "expired")
        self.assertEqual(years[0]["averageDurationMinutes"], 150.0)
        self.assertEqual(years[0]["latestUsedMinutes"], 180)
        self.assertEqual(years[0]["trendDelta"], -2.0)
        self.assertEqual(years[0]["durationRecommendation"]["recommendedDurationMinutes"], 161)
        self.assertTrue(years[0]["durationRecommendation"]["protectionTriggered"])
        self.assertEqual(years[0]["durationRecommendation"]["durationVersion"], "v2")
        self.assertEqual(years[0]["durationRecommendation"]["snapshot"]["performanceFactor"], 1.05)
        self.assertEqual(years[0]["durationRecommendation"]["snapshot"]["recentMetrics"]["averageUsedMinutes"], 150.0)
        self.assertEqual(years[0]["durationRecommendation"]["snapshot"]["recentMetrics"]["sampleSize"], 2)

        self.assertEqual(years[1]["year"], 2024)
        self.assertEqual(years[1]["attemptCount"], 1)
        self.assertEqual(years[1]["averageObjectiveScore"], 3.0)
        self.assertEqual(years[1]["averageObjectiveAccuracy"], 75.0)
        self.assertEqual(years[1]["durationRecommendation"]["recommendedDurationMinutes"], 166)
        self.assertFalse(years[1]["durationRecommendation"]["protectionTriggered"])
        self.assertEqual(years[1]["durationRecommendation"]["durationVersion"], "v2")
        self.assertEqual(years[1]["durationRecommendation"]["snapshot"]["performanceFactor"], 1.0)

        trend = payload["trend"]
        self.assertEqual(len(trend), 3)
        self.assertEqual(trend[0]["year"], 2024)
        self.assertEqual(trend[0]["objectiveAccuracy"], 75.0)
        self.assertEqual(trend[0]["usedMinutes"], 100)
        self.assertEqual(trend[1]["year"], 2025)
        self.assertEqual(trend[1]["status"], "expired")

    def test_yearly_stats_auto_expires_stale_in_progress_session(self) -> None:
        headers, user_id = self._register_and_get_auth_headers("exam_stats_stale_user")
        self._seed_stale_in_progress_session(user_id, year=2022)

        response = self.client.get(f"{settings.api_v1_prefix}/exams/stats/yearly?examCode={TEST_EXAM_CODE}", headers=headers)
        self.assertEqual(response.status_code, 200)

        payload = response.json()
        self.assertEqual(payload["overall"]["endedSessionCount"], 1)
        self.assertEqual(payload["overall"]["expiredSessionCount"], 1)
        self.assertEqual(payload["overall"]["submittedSessionCount"], 0)
        self.assertEqual(payload["years"][0]["year"], 2022)
        self.assertEqual(payload["years"][0]["latestStatus"], "expired")
        self.assertEqual(payload["years"][0]["durationRecommendation"]["recommendedDurationMinutes"], 174)
        self.assertTrue(payload["years"][0]["durationRecommendation"]["protectionTriggered"])
        self.assertEqual(payload["years"][0]["durationRecommendation"]["snapshot"]["performanceLevel"], "weak")
        self.assertEqual(payload["trend"][0]["status"], "expired")


if __name__ == "__main__":
    unittest.main()
