"""评论本地限流适配器测试。

这里验证当前基于数据库的评论频控实现，确保未来替换为 Redis 时行为基线不变。
"""

from datetime import datetime, timedelta, timezone
import os
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.adapters.comment_rate_limit_local import check_comment_rate_limit
from app.db.base import Base
from app.models import Comment, User


class CommentRateLimitLocalTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="comment-rate-limit-", suffix=".db", delete=False)
        self.temp_db.close()
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        Base.metadata.create_all(bind=self.engine)

        with self.SessionLocal() as db:
            user = User(account="rate_limit_user", password_hash="hashed", name="限流用户")
            db.add(user)
            db.commit()
            db.refresh(user)
            self.user_id = user.id

    def tearDown(self) -> None:
        self.engine.dispose()
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def _add_comment(
        self,
        *,
        content: str,
        question_uid: str = "thread_a",
        question_id: str = "1",
        seconds_ago: int = 0,
    ) -> None:
        created_at = datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)
        with self.SessionLocal() as db:
            db.add(
                Comment(
                    question_id=question_id,
                    question_uid=question_uid,
                    user_id=self.user_id,
                    content=content,
                    likes_count=0,
                    created_at=created_at,
                    updated_at=created_at,
                )
            )
            db.commit()

    def test_fourth_comment_within_window_is_rejected(self) -> None:
        self._add_comment(content="第一条", seconds_ago=25)
        self._add_comment(content="第二条", seconds_ago=20)
        self._add_comment(content="第三条", seconds_ago=5)

        with self.SessionLocal() as db:
            message = check_comment_rate_limit(
                db=db,
                user_id=self.user_id,
                thread_key="thread_a",
                normalized_content="第四条",
            )

        self.assertEqual(message, "发送过于频繁，请稍后再试")

    def test_duplicate_comment_in_same_thread_is_rejected(self) -> None:
        self._add_comment(content="这题先看边界条件", question_uid="thread_dup", seconds_ago=5)

        with self.SessionLocal() as db:
            message = check_comment_rate_limit(
                db=db,
                user_id=self.user_id,
                thread_key="thread_dup",
                normalized_content="这题先看边界条件",
            )

        self.assertEqual(message, "评论内容重复度过高，请补充有效信息后再发送")

    def test_comment_passes_after_time_window(self) -> None:
        self._add_comment(content="这题先看边界条件", question_uid="thread_old", seconds_ago=20)

        with self.SessionLocal() as db:
            message = check_comment_rate_limit(
                db=db,
                user_id=self.user_id,
                thread_key="thread_old",
                normalized_content="这题先看边界条件",
            )

        self.assertIsNone(message)

    def test_duplicate_check_only_matches_question_uid(self) -> None:
        self._add_comment(
            content="这题先看边界条件",
            question_uid="another_thread",
            question_id="thread_uid_only",
            seconds_ago=5,
        )

        with self.SessionLocal() as db:
            message = check_comment_rate_limit(
                db=db,
                user_id=self.user_id,
                thread_key="thread_uid_only",
                normalized_content="这题先看边界条件",
            )

        self.assertIsNone(message)


if __name__ == "__main__":
    unittest.main()
