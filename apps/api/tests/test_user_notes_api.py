import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from tests.support import ExamAwareClient


class UserNotesApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="notes-tests-", suffix=".db", delete=False)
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
        self.client = ExamAwareClient(TestClient(self.app))

    def tearDown(self) -> None:
        self.client.close()
        self.engine.dispose()
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def _register_and_get_auth_headers(self, account: str) -> dict[str, str]:
        payload = {"account": account, "password": "exam123456", "name": f"{account}_name"}
        response = self.client.post(f"{settings.api_v1_prefix}/auth/register", json=payload)
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def test_get_empty_note_returns_blank_payload(self) -> None:
        headers = self._register_and_get_auth_headers("notes_user_empty")
        response = self.client.get(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["examCode"], "408")
        self.assertEqual(body["pointId"], "408-DS-1-1")
        self.assertEqual(body["contentMarkdown"], "")
        self.assertIsNone(body["updatedAt"])

    def test_put_then_get_returns_written_content(self) -> None:
        headers = self._register_and_get_auth_headers("notes_user_put_get")
        put_response = self.client.put(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            json={"contentMarkdown": "# 线性表\n\n顺序存储 vs 链式存储。"},
            headers=headers,
        )
        self.assertEqual(put_response.status_code, 200)
        self.assertEqual(put_response.json()["contentMarkdown"], "# 线性表\n\n顺序存储 vs 链式存储。")
        self.assertIsNotNone(put_response.json()["updatedAt"])

        get_response = self.client.get(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            headers=headers,
        )
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(get_response.json()["contentMarkdown"], "# 线性表\n\n顺序存储 vs 链式存储。")

    def test_put_overwrites_previous_note_for_same_point(self) -> None:
        headers = self._register_and_get_auth_headers("notes_user_overwrite")
        self.client.put(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            json={"contentMarkdown": "first"},
            headers=headers,
        )
        self.client.put(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            json={"contentMarkdown": "second"},
            headers=headers,
        )
        response = self.client.get(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            headers=headers,
        )
        self.assertEqual(response.json()["contentMarkdown"], "second")

    def test_notes_do_not_leak_across_users(self) -> None:
        headers_a = self._register_and_get_auth_headers("notes_user_a")
        headers_b = self._register_and_get_auth_headers("notes_user_b")
        self.client.put(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            json={"contentMarkdown": "只属于 A 的笔记"},
            headers=headers_a,
        )
        response = self.client.get(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            headers=headers_b,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["contentMarkdown"], "")

    def test_notes_are_scoped_by_point_id(self) -> None:
        headers = self._register_and_get_auth_headers("notes_user_scope")
        self.client.put(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            json={"contentMarkdown": "A"},
            headers=headers,
        )
        self.client.put(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-2-1"},
            json={"contentMarkdown": "B"},
            headers=headers,
        )
        a = self.client.get(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            headers=headers,
        ).json()
        b = self.client.get(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-2-1"},
            headers=headers,
        ).json()
        self.assertEqual(a["contentMarkdown"], "A")
        self.assertEqual(b["contentMarkdown"], "B")

    def test_put_rejects_overlong_content(self) -> None:
        headers = self._register_and_get_auth_headers("notes_user_toolong")
        huge = "x" * (20 * 1024 + 10)
        response = self.client.put(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            json={"contentMarkdown": huge},
            headers=headers,
        )
        self.assertEqual(response.status_code, 400)
        detail = response.json()["detail"]
        self.assertIn("20", str(detail))

    def test_get_requires_auth(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
        )
        self.assertIn(response.status_code, (401, 403))

    def test_put_requires_auth(self) -> None:
        response = self.client.put(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": "408-DS-1-1"},
            json={"contentMarkdown": "x"},
        )
        self.assertIn(response.status_code, (401, 403))

    def test_polish_returns_upstream_text_when_api_key_configured(self) -> None:
        headers = self._register_and_get_auth_headers("notes_user_polish_ok")

        fake_response = MagicMock()
        fake_response.status_code = 200
        fake_response.content = b"{}"
        fake_response.json.return_value = {
            "choices": [{"message": {"content": "润色后的文本。"}}]
        }

        fake_client = MagicMock()
        fake_client.__enter__.return_value = fake_client
        fake_client.__exit__.return_value = False
        fake_client.post.return_value = fake_response

        with patch("app.services.note_polish_service.settings") as fake_settings:
            fake_settings.rubric_generation_api_key = "test-key"
            fake_settings.rubric_generation_base_url = "https://example.test/api/v1"
            fake_settings.rubric_generation_model = "google/gemini-2.5-flash"
            with patch("app.services.note_polish_service.httpx.Client", return_value=fake_client):
                response = self.client.post(
                    f"{settings.api_v1_prefix}/notes/polish",
                    json={"rawText": "原文片段。", "pointTitle": "线性表"},
                    headers=headers,
                )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["polishedText"], "润色后的文本。")
        self.assertFalse(body["fallback"])

        sent_payload = fake_client.post.call_args.kwargs["json"]
        self.assertEqual(sent_payload["model"], "google/gemini-2.5-flash")
        messages = sent_payload["messages"]
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("润色", messages[0]["content"])
        self.assertIn("原文片段", messages[1]["content"])
        self.assertIn("线性表", messages[1]["content"])

    def test_polish_falls_back_to_raw_text_when_api_key_missing(self) -> None:
        headers = self._register_and_get_auth_headers("notes_user_polish_nokey")
        with patch("app.services.note_polish_service.settings") as fake_settings:
            fake_settings.rubric_generation_api_key = ""
            response = self.client.post(
                f"{settings.api_v1_prefix}/notes/polish",
                json={"rawText": "原文片段。", "pointTitle": None},
                headers=headers,
            )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["polishedText"], "原文片段。")
        self.assertTrue(body["fallback"])

    def test_polish_requires_auth(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/notes/polish",
            json={"rawText": "x", "pointTitle": None},
        )
        self.assertIn(response.status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
