import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.models.exam_schedule import ExamSchedule
from app.models.user import User


class CountdownApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="countdown-tests-", suffix=".db", delete=False)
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

    def _seed_schedule(self, *, exam_code: str, exam_date: date, year: int | None = None) -> None:
        with self.SessionLocal() as session:
            session.add(ExamSchedule(exam_code=exam_code, year=year or exam_date.year, exam_date=exam_date))
            session.commit()

    def _register_and_get_auth_headers(self, account: str) -> dict[str, str]:
        payload = {"account": account, "password": "exam123456", "name": f"{account}_name"}
        response = self.client.post(f"{settings.api_v1_prefix}/auth/register", json=payload)
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def _backdate_user_created_at(self, account: str, new_date: date) -> None:
        with self.SessionLocal() as session:
            user = session.query(User).filter(User.account == account).one()
            user.created_at = new_date  # 单元测试里直接覆写用于模拟早先注册
            session.add(user)
            session.commit()

    def test_countdown_without_auth_omits_persisted_days(self) -> None:
        today = date.today()
        future = today + timedelta(days=100)
        self._seed_schedule(exam_code="408", exam_date=future)

        response = self.client.get(
            f"{settings.api_v1_prefix}/countdown",
            params={"examCode": "408"},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["examCode"], "408")
        self.assertEqual(body["examDate"], future.isoformat())
        self.assertEqual(body["daysRemaining"], 100)
        self.assertIsNone(body["daysPersisted"])
        self.assertIsNone(body["startedAt"])
        self.assertEqual(body["phase"], "strengthen")
        self.assertEqual(body["phaseLabel"], "强化冲刺")

    def test_countdown_with_auth_returns_persisted_days_from_created_at(self) -> None:
        today = date.today()
        future = today + timedelta(days=50)
        self._seed_schedule(exam_code="408", exam_date=future)

        account = "countdown_user_persist"
        headers = self._register_and_get_auth_headers(account)
        persist_days = 120
        started = today - timedelta(days=persist_days)
        self._backdate_user_created_at(account, started)

        response = self.client.get(
            f"{settings.api_v1_prefix}/countdown",
            params={"examCode": "408"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["daysRemaining"], 50)
        self.assertEqual(body["daysPersisted"], persist_days)
        self.assertEqual(body["startedAt"], started.isoformat())
        self.assertEqual(body["phase"], "sprint")

    def test_countdown_picks_next_schedule_when_latest_already_passed(self) -> None:
        today = date.today()
        past = today - timedelta(days=30)
        upcoming = today + timedelta(days=300)
        self._seed_schedule(exam_code="408", exam_date=past, year=past.year)
        self._seed_schedule(exam_code="408", exam_date=upcoming, year=upcoming.year)

        response = self.client.get(
            f"{settings.api_v1_prefix}/countdown",
            params={"examCode": "408"},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["examDate"], upcoming.isoformat())
        self.assertEqual(body["daysRemaining"], 300)
        self.assertEqual(body["phase"], "baseline")

    def test_countdown_returns_passed_state_when_only_past_schedule_exists(self) -> None:
        today = date.today()
        past = today - timedelta(days=5)
        self._seed_schedule(exam_code="408", exam_date=past, year=past.year)

        response = self.client.get(
            f"{settings.api_v1_prefix}/countdown",
            params={"examCode": "408"},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["daysRemaining"], -5)
        self.assertEqual(body["phase"], "passed")

    def test_countdown_returns_404_when_no_schedule_configured(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/countdown",
            params={"examCode": "199"},
        )
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
