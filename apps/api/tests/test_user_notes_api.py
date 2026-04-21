import os
import tempfile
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
from tests.support import ExamAwareClient


class UserNotesApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_upload_dir = tempfile.TemporaryDirectory(prefix="notes-upload-tests-")
        self.original_upload_root = settings.upload_root
        self.original_user_note_upload_max_bytes = settings.user_note_upload_max_bytes
        settings.upload_root = self.temp_upload_dir.name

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
        settings.upload_root = self.original_upload_root
        settings.user_note_upload_max_bytes = self.original_user_note_upload_max_bytes
        self.temp_upload_dir.cleanup()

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

    def test_upload_image_saves_file_and_returns_markdown(self) -> None:
        headers = self._register_and_get_auth_headers("notes_upload_ok")
        response = self.client.post(
            f"{settings.api_v1_prefix}/notes/upload-image",
            files={"file": ("sketch.png", b"\x89PNG\r\n\x1a\nmock-body", "image/png")},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["assetUrl"].startswith(f"/{settings.user_note_upload_dir}/"))
        self.assertTrue(body["assetUrl"].endswith(".png"))
        self.assertEqual(body["altText"], "图片")
        self.assertIn(body["assetUrl"], body["markdown"])

        relative = body["assetUrl"].lstrip("/")
        saved_path = Path(self.temp_upload_dir.name) / relative
        self.assertTrue(saved_path.exists())

    def test_upload_image_rejects_non_image_payload(self) -> None:
        headers = self._register_and_get_auth_headers("notes_upload_bad_mime")
        response = self.client.post(
            f"{settings.api_v1_prefix}/notes/upload-image",
            files={"file": ("note.txt", b"not-an-image", "text/plain")},
            headers=headers,
        )
        self.assertEqual(response.status_code, 400)

    def test_upload_image_rejects_invalid_magic_bytes(self) -> None:
        headers = self._register_and_get_auth_headers("notes_upload_bad_magic")
        response = self.client.post(
            f"{settings.api_v1_prefix}/notes/upload-image",
            files={"file": ("fake.png", b"not-actually-a-png", "image/png")},
            headers=headers,
        )
        self.assertEqual(response.status_code, 400)

    def test_upload_image_rejects_oversized_payload(self) -> None:
        headers = self._register_and_get_auth_headers("notes_upload_too_big")
        settings.user_note_upload_max_bytes = 32
        oversized = b"\x89PNG\r\n\x1a\n" + (b"x" * 64)
        response = self.client.post(
            f"{settings.api_v1_prefix}/notes/upload-image",
            files={"file": ("big.png", oversized, "image/png")},
            headers=headers,
        )
        self.assertEqual(response.status_code, 413)

    def test_upload_image_requires_auth(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/notes/upload-image",
            files={"file": ("sketch.png", b"\x89PNG\r\n\x1a\nmock-body", "image/png")},
        )
        self.assertIn(response.status_code, (401, 403))

    def test_upload_image_segregates_users_by_directory(self) -> None:
        headers_a = self._register_and_get_auth_headers("notes_upload_user_a")
        headers_b = self._register_and_get_auth_headers("notes_upload_user_b")

        response_a = self.client.post(
            f"{settings.api_v1_prefix}/notes/upload-image",
            files={"file": ("a.png", b"\x89PNG\r\n\x1a\nA-body", "image/png")},
            headers=headers_a,
        )
        response_b = self.client.post(
            f"{settings.api_v1_prefix}/notes/upload-image",
            files={"file": ("b.png", b"\x89PNG\r\n\x1a\nB-body", "image/png")},
            headers=headers_b,
        )
        self.assertEqual(response_a.status_code, 200)
        self.assertEqual(response_b.status_code, 200)
        url_a = response_a.json()["assetUrl"]
        url_b = response_b.json()["assetUrl"]
        self.assertNotEqual(url_a, url_b)
        # 两个用户存到不同的子目录下，URL 中可以看到不同的 userId 前缀。
        parts_a = url_a.strip("/").split("/")
        parts_b = url_b.strip("/").split("/")
        self.assertNotEqual(parts_a[1], parts_b[1])


    def _put_note(self, headers: dict[str, str], point_id: str, content: str) -> None:
        response = self.client.put(
            f"{settings.api_v1_prefix}/notes",
            params={"pointId": point_id},
            json={"contentMarkdown": content},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)

    def test_search_returns_hits_sorted_by_updated_desc(self) -> None:
        headers = self._register_and_get_auth_headers("notes_search_sorted")
        self._put_note(headers, "408-DS-1-1", "线性表用 KMP 可以加速匹配。")
        self._put_note(headers, "408-DS-2-1", "栈和队列都是线性结构，KMP 不相关。")
        self._put_note(headers, "408-DS-3-1", "树与二叉树与 KMP 无关，这条只是混淆项。")
        # 再次写入第一条让它变成最新
        self._put_note(headers, "408-DS-1-1", "线性表用 KMP 可以加速匹配。更新后。")

        response = self.client.get(
            f"{settings.api_v1_prefix}/notes/search",
            params={"keyword": "KMP"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["keywords"], ["KMP"])
        self.assertEqual(body["total"], 3)
        point_ids = [hit["pointId"] for hit in body["hits"]]
        self.assertEqual(point_ids[0], "408-DS-1-1")
        for hit in body["hits"]:
            self.assertIn('class="match-highlight"', hit["snippetHtml"])

    def test_search_multi_keyword_and_filter(self) -> None:
        headers = self._register_and_get_auth_headers("notes_search_and")
        self._put_note(headers, "408-DS-1-1", "KMP 算法里 next 数组是核心。")
        self._put_note(headers, "408-DS-2-1", "KMP 算法的匹配过程无 failure 概念。")
        self._put_note(headers, "408-DS-3-1", "栈和队列与 next 数组无关。")

        response = self.client.get(
            f"{settings.api_v1_prefix}/notes/search",
            params={"keyword": "KMP next"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(sorted(body["keywords"]), ["KMP", "next"])
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["hits"][0]["pointId"], "408-DS-1-1")

    def test_search_empty_result_when_no_match(self) -> None:
        headers = self._register_and_get_auth_headers("notes_search_empty")
        self._put_note(headers, "408-DS-1-1", "只跟线性表相关的笔记。")
        response = self.client.get(
            f"{settings.api_v1_prefix}/notes/search",
            params={"keyword": "KMP"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["hits"], [])

    def test_search_does_not_leak_across_users(self) -> None:
        headers_a = self._register_and_get_auth_headers("notes_search_user_a")
        headers_b = self._register_and_get_auth_headers("notes_search_user_b")
        self._put_note(headers_a, "408-DS-1-1", "A 的 KMP 笔记")

        response = self.client.get(
            f"{settings.api_v1_prefix}/notes/search",
            params={"keyword": "KMP"},
            headers=headers_b,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["hits"], [])

    def test_search_snippet_highlights_match_html_safely(self) -> None:
        headers = self._register_and_get_auth_headers("notes_search_xss")
        self._put_note(headers, "408-DS-1-1", "<script>alert('x')</script> KMP 在这里")
        response = self.client.get(
            f"{settings.api_v1_prefix}/notes/search",
            params={"keyword": "KMP"},
            headers=headers,
        )
        snippet = response.json()["hits"][0]["snippetHtml"]
        self.assertNotIn("<script>", snippet)
        self.assertIn("&lt;script&gt;", snippet)
        self.assertIn('<span class="match-highlight">KMP</span>', snippet)

    def test_search_blank_keyword_returns_422(self) -> None:
        headers = self._register_and_get_auth_headers("notes_search_blank")
        response = self.client.get(
            f"{settings.api_v1_prefix}/notes/search",
            params={"keyword": ""},
            headers=headers,
        )
        self.assertEqual(response.status_code, 422)

    def test_search_requires_auth(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/notes/search",
            params={"keyword": "KMP"},
        )
        self.assertIn(response.status_code, (401, 403))

    def test_search_caps_hits_to_limit(self) -> None:
        headers = self._register_and_get_auth_headers("notes_search_cap")
        for idx in range(25):
            self._put_note(headers, f"408-DS-1-{idx}", "KMP 相关笔记")
        response = self.client.get(
            f"{settings.api_v1_prefix}/notes/search",
            params={"keyword": "KMP"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(response.json()["total"], 20)


if __name__ == "__main__":
    unittest.main()
