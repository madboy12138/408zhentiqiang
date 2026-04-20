import os
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api.deps import get_current_admin_user
from app.api.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.models import User
from app.services import knowledge_authoring


class GuidesApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="guides-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.temp_guides_dir = tempfile.TemporaryDirectory(prefix="guides-content-")
        self.original_guide_source_root = knowledge_authoring.DEFAULT_GUIDE_SOURCE_ROOT
        knowledge_authoring.DEFAULT_GUIDE_SOURCE_ROOT = Path(self.temp_guides_dir.name)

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

        self.admin_user = User(account="admin", password_hash="x", name="Admin", role="admin")
        self.app.dependency_overrides[get_db] = override_get_db
        self.app.dependency_overrides[get_current_admin_user] = lambda: self.admin_user
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        self.engine.dispose()
        knowledge_authoring.DEFAULT_GUIDE_SOURCE_ROOT = self.original_guide_source_root
        self.temp_guides_dir.cleanup()
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def publish_guide(self, payload: dict) -> dict:
        response = self.client.post(f"{settings.api_v1_prefix}/admin/guides/publish", json=payload)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_admin_guide_preview_save_publish_and_load_work_end_to_end(self) -> None:
        payload = {
            "examCode": "408",
            "kind": "subject",
            "section": "ds",
            "chapterNumber": "",
            "pointId": "",
            "title": "数据结构总览",
            "summary": "先从课程主线理解这门课。",
            "contentMarkdown": "## 课程主线\n\n先建立数据结构的知识树。",
            "overwrite": True,
        }

        preview_response = self.client.post(f"{settings.api_v1_prefix}/admin/guides/preview", json=payload)
        self.assertEqual(preview_response.status_code, 200)
        preview_payload = preview_response.json()
        self.assertEqual(preview_payload["guide"]["kind"], "subject")
        preview_target = Path(preview_payload["targetPath"])
        self.assertEqual(preview_target.name, "index.md")
        self.assertEqual(preview_target.parent.name, "ds")

        save_response = self.client.post(f"{settings.api_v1_prefix}/admin/guides/save-markdown", json=payload)
        self.assertEqual(save_response.status_code, 200)
        save_payload = save_response.json()
        self.assertTrue(Path(save_payload["savedPath"]).exists())

        publish_payload = self.publish_guide(payload)
        self.assertEqual(publish_payload["publishAction"], "inserted")
        self.assertEqual(publish_payload["guide"]["title"], "数据结构总览")

        load_response = self.client.get(
            f"{settings.api_v1_prefix}/admin/guides/load",
            params={"exam_code": "408", "kind": "subject", "section": "ds"},
        )
        self.assertEqual(load_response.status_code, 200)
        load_payload = load_response.json()
        self.assertEqual(load_payload["sourceSummary"]["loadedFrom"], "markdown")
        self.assertEqual(load_payload["sourceSummary"]["syncStatus"], "synced")
        self.assertEqual(load_payload["guide"]["summary"], "先从课程主线理解这门课。")

    def test_resolve_prefers_point_then_falls_back_to_chapter_and_subject(self) -> None:
        self.publish_guide(
            {
                "examCode": "408",
                "kind": "subject",
                "section": "ds",
                "chapterNumber": "",
                "pointId": "",
                "title": "数据结构总览",
                "summary": "课程级总览",
                "contentMarkdown": "## 总览\n\n这是学科总览。",
                "overwrite": True,
            }
        )
        self.publish_guide(
            {
                "examCode": "408",
                "kind": "chapter",
                "section": "ds",
                "chapterNumber": "1",
                "pointId": "",
                "title": "绪论与算法复杂度",
                "summary": "章节级导读",
                "contentMarkdown": "## 第一章\n\n这是章节导读。",
                "overwrite": True,
            }
        )
        self.publish_guide(
            {
                "examCode": "408",
                "kind": "point",
                "section": "ds",
                "chapterNumber": "1",
                "pointId": "408-DS-1-1",
                "title": "算法复杂度分析",
                "summary": "考点级讲解",
                "contentMarkdown": "## 考点正文\n\n这是考点讲解。",
                "overwrite": True,
            }
        )

        point_response = self.client.get(
            f"{settings.api_v1_prefix}/guides/resolve",
            params={"examCode": "408", "section": "ds", "chapter_id": "ds-chapter-1", "point_id": "408-DS-1-1"},
        )
        self.assertEqual(point_response.status_code, 200)
        point_payload = point_response.json()
        self.assertEqual(point_payload["resolvedKind"], "point")
        self.assertTrue(point_payload["hasExactMatch"])
        self.assertEqual(point_payload["guide"]["title"], "算法复杂度分析")

        chapter_fallback_response = self.client.get(
            f"{settings.api_v1_prefix}/guides/resolve",
            params={"examCode": "408", "section": "ds", "chapter_id": "ds-chapter-1", "point_id": "DS-1-2"},
        )
        self.assertEqual(chapter_fallback_response.status_code, 200)
        chapter_fallback_payload = chapter_fallback_response.json()
        self.assertEqual(chapter_fallback_payload["resolvedKind"], "chapter")
        self.assertFalse(chapter_fallback_payload["hasExactMatch"])
        self.assertEqual(chapter_fallback_payload["guide"]["title"], "绪论与算法复杂度")
        self.assertEqual(chapter_fallback_payload["fallbackTrail"], ["point", "chapter"])

        subject_fallback_response = self.client.get(
            f"{settings.api_v1_prefix}/guides/resolve",
            params={"examCode": "408", "section": "ds", "chapter_id": "ds-chapter-2"},
        )
        self.assertEqual(subject_fallback_response.status_code, 200)
        subject_fallback_payload = subject_fallback_response.json()
        self.assertEqual(subject_fallback_payload["resolvedKind"], "subject")
        self.assertFalse(subject_fallback_payload["hasExactMatch"])
        self.assertEqual(subject_fallback_payload["guide"]["title"], "数据结构总览")

    def test_invalid_point_payload_is_rejected(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/guides/preview",
            json={
                "examCode": "408",
                "kind": "point",
                "section": "ds",
                "chapterNumber": "1",
                "pointId": "408-OS-2-1",
                "title": "非法考点",
                "summary": "",
                "contentMarkdown": "## 正文\n\n这里是正文。",
                "overwrite": True,
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("pointId 与 section 不一致", response.json()["detail"])

    def test_save_markdown_only_does_not_leak_to_learning_end_until_publish(self) -> None:
        payload = {
            "examCode": "408",
            "kind": "point",
            "section": "ds",
            "chapterNumber": "1",
            "pointId": "408-DS-1-1",
            "title": "未发布草稿",
            "summary": "这还是草稿",
            "contentMarkdown": "## 草稿内容\n\n还没有发布。",
            "overwrite": True,
        }

        save_response = self.client.post(f"{settings.api_v1_prefix}/admin/guides/save-markdown", json=payload)
        self.assertEqual(save_response.status_code, 200)

        resolve_before_publish = self.client.get(
            f"{settings.api_v1_prefix}/guides/resolve",
            params={"examCode": "408", "section": "ds", "chapter_id": "ds-chapter-1", "point_id": "408-DS-1-1"},
        )
        self.assertEqual(resolve_before_publish.status_code, 200)
        self.assertIsNone(resolve_before_publish.json()["guide"])
        self.assertEqual(resolve_before_publish.json()["resolvedKind"], "")

        publish_response = self.client.post(f"{settings.api_v1_prefix}/admin/guides/publish", json=payload)
        self.assertEqual(publish_response.status_code, 200)

        resolve_after_publish = self.client.get(
            f"{settings.api_v1_prefix}/guides/resolve",
            params={"examCode": "408", "section": "ds", "chapter_id": "ds-chapter-1", "point_id": "408-DS-1-1"},
        )
        self.assertEqual(resolve_after_publish.status_code, 200)
        self.assertEqual(resolve_after_publish.json()["resolvedKind"], "point")
        self.assertEqual(resolve_after_publish.json()["guide"]["title"], "未发布草稿")


if __name__ == "__main__":
    unittest.main()
