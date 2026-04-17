import json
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
from tests.support import build_question


class CommentsApiTestCase(unittest.TestCase):
    def assert_not_contains_legacy_keys(self, payload: object, *keys: str) -> None:
        encoded = json.dumps(payload, ensure_ascii=False)
        for key in keys:
            self.assertNotIn(f'"{key}"', encoded)

    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="comments-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        Base.metadata.create_all(bind=self.engine)
        self._seed_question()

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

    def _seed_question(self) -> None:
        with self.SessionLocal() as db:
            db.add(
                build_question(
                    question_uid="q_comments_choice",
                    exam_code="408",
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
                    ],
                    answer="A",
                    sub_questions=[],
                )
            )
            db.commit()

    def _register(self, account: str) -> dict[str, str]:
        response = self.client.post(
            f"{settings.api_v1_prefix}/auth/register",
            json={
                "account": account,
                "password": "comments123456",
                "name": f"{account}_name",
            },
        )
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def test_comment_thread_like_and_delete_flow(self) -> None:
        owner_headers = self._register("comments_owner")
        other_headers = self._register("comments_other")

        create_parent_response = self.client.post(
            f"{settings.api_v1_prefix}/comments",
            json={
                "examCode": "408",
                "questionUid": "q_comments_choice",
                "content": "主评论",
            },
            headers=owner_headers,
        )
        self.assertEqual(create_parent_response.status_code, 200)
        parent_id = create_parent_response.json()["id"]

        create_reply_response = self.client.post(
            f"{settings.api_v1_prefix}/comments",
            json={
                "examCode": "408",
                "questionUid": "q_comments_choice",
                "content": "回复评论",
                "parentId": parent_id,
            },
            headers=owner_headers,
        )
        self.assertEqual(create_reply_response.status_code, 200)

        list_response = self.client.get(
            f"{settings.api_v1_prefix}/comments?examCode=408&questionUid=q_comments_choice",
            headers=owner_headers,
        )
        self.assertEqual(list_response.status_code, 200)
        self.assert_not_contains_legacy_keys(list_response.json(), "question_uid", "question_id", "comment_id", "parent_id")
        items = list_response.json()["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["content"], "主评论")
        self.assertEqual(len(items[0]["replies"]), 1)

        like_response = self.client.post(
            f"{settings.api_v1_prefix}/comments/{parent_id}/like",
            headers=other_headers,
        )
        self.assertEqual(like_response.status_code, 200)
        self.assertEqual(like_response.json()["likes"], 1)
        self.assertTrue(like_response.json()["isLiked"])

        unlike_response = self.client.post(
            f"{settings.api_v1_prefix}/comments/{parent_id}/like",
            headers=other_headers,
        )
        self.assertEqual(unlike_response.status_code, 200)
        self.assertEqual(unlike_response.json()["likes"], 0)
        self.assertFalse(unlike_response.json()["isLiked"])

        forbidden_delete_response = self.client.delete(
            f"{settings.api_v1_prefix}/comments/{parent_id}",
            headers=other_headers,
        )
        self.assertEqual(forbidden_delete_response.status_code, 403)

        delete_response = self.client.delete(
            f"{settings.api_v1_prefix}/comments/{parent_id}",
            headers=owner_headers,
        )
        self.assertEqual(delete_response.status_code, 200)

        list_after_delete_response = self.client.get(
            f"{settings.api_v1_prefix}/comments?examCode=408&questionUid=q_comments_choice",
            headers=owner_headers,
        )
        self.assertEqual(list_after_delete_response.status_code, 200)
        self.assertEqual(list_after_delete_response.json()["items"], [])

    def test_comment_creation_rejects_advertisement(self) -> None:
        headers = self._register("comments_ad_user")

        response = self.client.post(
            f"{settings.api_v1_prefix}/comments",
            json={
                "examCode": "408",
                "questionUid": "q_comments_choice",
                "content": "不会的加 vx 123456，我可以包过",
            },
            headers=headers,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "评论内容可能包含广告或引流信息，请调整后再发送")

    def test_comment_creation_rejects_duplicate_in_short_window(self) -> None:
        headers = self._register("comments_dup_user")

        first_response = self.client.post(
            f"{settings.api_v1_prefix}/comments",
            json={
                "examCode": "408",
                "questionUid": "q_comments_choice",
                "content": "我觉得这题先看边界条件",
            },
            headers=headers,
        )
        self.assertEqual(first_response.status_code, 200)

        second_response = self.client.post(
            f"{settings.api_v1_prefix}/comments",
            json={
                "examCode": "408",
                "questionUid": "q_comments_choice",
                "content": "我觉得这题先看边界条件",
            },
            headers=headers,
        )

        self.assertEqual(second_response.status_code, 400)
        self.assertEqual(second_response.json()["detail"], "评论内容重复度过高，请补充有效信息后再发送")

    def test_list_comments_rejects_legacy_snake_case_query_param(self) -> None:
        headers = self._register("comments_query_user")

        response = self.client.get(
            f"{settings.api_v1_prefix}/comments?examCode=408&question_uid=q_comments_choice",
            headers=headers,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "questionUid 不能为空")


if __name__ == "__main__":
    unittest.main()
