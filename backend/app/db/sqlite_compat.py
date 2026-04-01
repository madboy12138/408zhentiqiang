"""SQLite 专用的 schema 兼容处理工具。

这个项目的本地 SQLite 数据库会原地演进。遇到无法安全用 `ALTER TABLE`
表达的变更时，这些辅助函数会重建表、清理或合并旧数据，再补回索引。
"""

from sqlalchemy import text


def sqlite_has_column(connection, table_name: str, column_name: str) -> bool:
    columns = connection.execute(text(f"PRAGMA table_info({table_name})")).mappings().all()
    return any(str(column.get("name")) == column_name for column in columns)


def sqlite_ensure_column(connection, table_name: str, column_name: str, ddl: str) -> None:
    if sqlite_has_column(connection, table_name, column_name):
        return
    connection.execute(text(ddl))


def sqlite_drop_table_if_exists(connection, table_name: str) -> None:
    connection.execute(text(f"DROP TABLE IF EXISTS {table_name}"))


def sqlite_has_unique_index(connection, table_name: str, columns: tuple[str, ...]) -> bool:
    indexes = connection.execute(text(f"PRAGMA index_list({table_name})")).mappings().all()
    for index in indexes:
        if not int(index.get("unique") or 0):
            continue
        index_name = str(index.get("name") or "")
        if not index_name:
            continue
        index_columns = connection.execute(text(f"PRAGMA index_info('{index_name}')")).mappings().all()
        if tuple(str(column.get("name") or "") for column in index_columns) == columns:
            return True
    return False


def sqlite_rebuild_user_question_tags_table(connection) -> None:
    # SQLite 不能直接替换唯一约束，所以这里通过重建表切到
    # `question_uid` 唯一模型，并为每个用户题目组合只保留最新一条记录。
    has_uid_unique = sqlite_has_unique_index(connection, "user_question_tags", ("user_id", "question_uid"))
    has_legacy_unique = sqlite_has_unique_index(connection, "user_question_tags", ("user_id", "year", "question_id"))
    if has_uid_unique and not has_legacy_unique:
        return

    question_rows = connection.execute(
        text("SELECT question_uid, year, question_id FROM questions WHERE TRIM(question_uid) <> ''")
    ).mappings().all()
    question_meta_by_uid = {
        str(row["question_uid"]): {"year": int(row["year"]), "question_id": int(row["question_id"])}
        for row in question_rows
    }
    question_uid_by_legacy = {
        (int(row["year"]), int(row["question_id"])): str(row["question_uid"])
        for row in question_rows
    }

    rows = connection.execute(
        text(
            """
            SELECT id, user_id, question_uid, year, question_id, tag, created_at, updated_at
            FROM user_question_tags
            ORDER BY updated_at DESC, created_at DESC, id DESC
            """
        )
    ).mappings().all()

    deduped_rows: list[dict] = []
    seen_keys: set[tuple[int, str]] = set()
    for row in rows:
        # 上面已经按最新优先排序，因此这里第一次保留下来的记录
        # 就是旧重复数据合并后的权威版本。
        normalized_uid = str(row["question_uid"] or "").strip()
        if not normalized_uid:
            normalized_uid = question_uid_by_legacy.get((int(row["year"]), int(row["question_id"])), "")
        question_meta = question_meta_by_uid.get(normalized_uid)
        if not normalized_uid or not question_meta:
            continue

        dedupe_key = (int(row["user_id"]), normalized_uid)
        if dedupe_key in seen_keys:
            continue

        deduped_rows.append(
            {
                "id": int(row["id"]),
                "user_id": int(row["user_id"]),
                "question_uid": normalized_uid,
                "year": question_meta["year"],
                "question_id": question_meta["question_id"],
                "tag": str(row["tag"] or "").strip(),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
        )
        seen_keys.add(dedupe_key)

    connection.execute(text("DROP TABLE IF EXISTS user_question_tags__legacy_q_uid"))
    connection.execute(text("ALTER TABLE user_question_tags RENAME TO user_question_tags__legacy_q_uid"))
    connection.execute(
        text(
            """
            CREATE TABLE user_question_tags (
                id INTEGER NOT NULL PRIMARY KEY,
                user_id INTEGER NOT NULL,
                question_uid VARCHAR(64) NOT NULL DEFAULT '',
                year INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                tag VARCHAR(16) NOT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_user_question_tag_user_question_uid UNIQUE (user_id, question_uid),
                FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
    )

    for row in deduped_rows:
        connection.execute(
            text(
                """
                INSERT INTO user_question_tags (
                    id, user_id, question_uid, year, question_id, tag, created_at, updated_at
                ) VALUES (
                    :id, :user_id, :question_uid, :year, :question_id, :tag, :created_at, :updated_at
                )
                """
            ),
            row,
        )

    connection.execute(text("DROP TABLE user_question_tags__legacy_q_uid"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_user_question_tags_user_id ON user_question_tags(user_id)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_user_question_tags_question_uid ON user_question_tags(question_uid)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_user_question_tags_year ON user_question_tags(year)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_user_question_tags_question_id ON user_question_tags(question_id)"))


def sqlite_rebuild_wrong_book_items_table(connection) -> None:
    # 错题本历史数据里可能存在重复行，重建表可以把它们安全合并到
    # 新的 `user_id + question_uid` 唯一模型下。
    has_uid_unique = sqlite_has_unique_index(connection, "wrong_book_items", ("user_id", "question_uid"))
    has_legacy_unique = sqlite_has_unique_index(connection, "wrong_book_items", ("user_id", "year", "question_id"))
    if has_uid_unique and not has_legacy_unique:
        return

    question_rows = connection.execute(
        text("SELECT question_uid, year, question_id FROM questions WHERE TRIM(question_uid) <> ''")
    ).mappings().all()
    question_meta_by_uid = {
        str(row["question_uid"]): {"year": int(row["year"]), "question_id": int(row["question_id"])}
        for row in question_rows
    }
    question_uid_by_legacy = {
        (int(row["year"]), int(row["question_id"])): str(row["question_uid"])
        for row in question_rows
    }

    rows = connection.execute(
        text(
            """
            SELECT id, user_id, question_uid, year, question_id, count, last_triggered_at, created_at, updated_at
            FROM wrong_book_items
            ORDER BY last_triggered_at DESC, updated_at DESC, created_at DESC, id DESC
            """
        )
    ).mappings().all()

    merged_by_key: dict[tuple[int, str], dict] = {}
    for row in rows:
        normalized_uid = str(row["question_uid"] or "").strip()
        if not normalized_uid:
            normalized_uid = question_uid_by_legacy.get((int(row["year"]), int(row["question_id"])), "")
        question_meta = question_meta_by_uid.get(normalized_uid)
        if not normalized_uid or not question_meta:
            continue

        dedupe_key = (int(row["user_id"]), normalized_uid)
        existing = merged_by_key.get(dedupe_key)
        if existing is None:
            merged_by_key[dedupe_key] = {
                "id": int(row["id"]),
                "user_id": int(row["user_id"]),
                "question_uid": normalized_uid,
                "year": question_meta["year"],
                "question_id": question_meta["question_id"],
                "count": int(row["count"] or 1),
                "last_triggered_at": row["last_triggered_at"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            continue

        # 合并时保留更大的触发次数和更有价值的时间戳，
        # 尽量完整继承用户已有的错题历史。
        existing["count"] = max(int(existing["count"] or 1), int(row["count"] or 1))
        if row["last_triggered_at"] and (not existing["last_triggered_at"] or row["last_triggered_at"] > existing["last_triggered_at"]):
            existing["last_triggered_at"] = row["last_triggered_at"]
        if row["created_at"] and (not existing["created_at"] or row["created_at"] < existing["created_at"]):
            existing["created_at"] = row["created_at"]
        if row["updated_at"] and (not existing["updated_at"] or row["updated_at"] > existing["updated_at"]):
            existing["updated_at"] = row["updated_at"]

    connection.execute(text("DROP TABLE IF EXISTS wrong_book_items__legacy_q_uid"))
    connection.execute(text("ALTER TABLE wrong_book_items RENAME TO wrong_book_items__legacy_q_uid"))
    connection.execute(
        text(
            """
            CREATE TABLE wrong_book_items (
                id INTEGER NOT NULL PRIMARY KEY,
                user_id INTEGER NOT NULL,
                question_uid VARCHAR(64) NOT NULL DEFAULT '',
                year INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                count INTEGER NOT NULL DEFAULT 1,
                last_triggered_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_wrong_book_user_question_uid UNIQUE (user_id, question_uid),
                FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
    )

    for row in merged_by_key.values():
        connection.execute(
            text(
                """
                INSERT INTO wrong_book_items (
                    id, user_id, question_uid, year, question_id, count, last_triggered_at, created_at, updated_at
                ) VALUES (
                    :id, :user_id, :question_uid, :year, :question_id, :count, :last_triggered_at, :created_at, :updated_at
                )
                """
            ),
            row,
        )

    connection.execute(text("DROP TABLE wrong_book_items__legacy_q_uid"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_wrong_book_items_user_id ON wrong_book_items(user_id)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_wrong_book_items_question_uid ON wrong_book_items(question_uid)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_wrong_book_items_year ON wrong_book_items(year)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_wrong_book_items_question_id ON wrong_book_items(question_id)"))


def prepare_sqlite_schema(connection) -> None:
    # `exam_review_items` served a removed reviewStatus workflow and is safe to drop now.
    sqlite_drop_table_if_exists(connection, "exam_review_items")
    sqlite_ensure_column(
        connection,
        "users",
        "avatar",
        "ALTER TABLE users ADD COLUMN avatar VARCHAR(512) NOT NULL DEFAULT ''",
    )
    sqlite_ensure_column(
        connection,
        "users",
        "role",
        "ALTER TABLE users ADD COLUMN role VARCHAR(32) NOT NULL DEFAULT 'user'",
    )
    sqlite_ensure_column(
        connection,
        "questions",
        "question_uid",
        "ALTER TABLE questions ADD COLUMN question_uid VARCHAR(64) NOT NULL DEFAULT ''",
    )
    sqlite_ensure_column(
        connection,
        "questions",
        "grading_rubric",
        "ALTER TABLE questions ADD COLUMN grading_rubric JSON NOT NULL DEFAULT '{}'",
    )
    sqlite_ensure_column(
        connection,
        "questions",
        "grading_rubric_draft",
        "ALTER TABLE questions ADD COLUMN grading_rubric_draft JSON NOT NULL DEFAULT '{}'",
    )
    sqlite_ensure_column(
        connection,
        "user_question_tags",
        "question_uid",
        "ALTER TABLE user_question_tags ADD COLUMN question_uid VARCHAR(64) NOT NULL DEFAULT ''",
    )
    sqlite_ensure_column(
        connection,
        "wrong_book_items",
        "question_uid",
        "ALTER TABLE wrong_book_items ADD COLUMN question_uid VARCHAR(64) NOT NULL DEFAULT ''",
    )
    sqlite_ensure_column(
        connection,
        "user_answer_submissions",
        "question_uid",
        "ALTER TABLE user_answer_submissions ADD COLUMN question_uid VARCHAR(64) NOT NULL DEFAULT ''",
    )
    sqlite_ensure_column(
        connection,
        "comments",
        "question_uid",
        "ALTER TABLE comments ADD COLUMN question_uid VARCHAR(64) NOT NULL DEFAULT ''",
    )
    sqlite_ensure_column(
        connection,
        "exam_session_answers",
        "subjective_grading_status",
        "ALTER TABLE exam_session_answers ADD COLUMN subjective_grading_status VARCHAR(32) NOT NULL DEFAULT 'not_applicable'",
    )
    sqlite_ensure_column(
        connection,
        "exam_session_answers",
        "subjective_grading_summary",
        "ALTER TABLE exam_session_answers ADD COLUMN subjective_grading_summary TEXT NOT NULL DEFAULT ''",
    )
    sqlite_ensure_column(
        connection,
        "exam_session_answers",
        "subjective_grading_result",
        "ALTER TABLE exam_session_answers ADD COLUMN subjective_grading_result JSON NOT NULL DEFAULT '{}'",
    )
    sqlite_ensure_column(
        connection,
        "exam_session_answers",
        "subjective_graded_at",
        "ALTER TABLE exam_session_answers ADD COLUMN subjective_graded_at DATETIME NULL",
    )
    sqlite_ensure_column(
        connection,
        "exam_session_answers",
        "subjective_grading_error",
        "ALTER TABLE exam_session_answers ADD COLUMN subjective_grading_error TEXT NOT NULL DEFAULT ''",
    )
    sqlite_ensure_column(
        connection,
        "exam_sessions",
        "reviewed_at",
        "ALTER TABLE exam_sessions ADD COLUMN reviewed_at DATETIME NULL",
    )

    # 历史本地运行中，外键约束未完全生效时可能写入过孤儿数据，
    # 因此先清理脏数据，再进入后续索引和重建步骤。
    connection.execute(text("DELETE FROM user_answer_submissions WHERE user_id NOT IN (SELECT id FROM users)"))
    connection.execute(text("DELETE FROM user_question_tags WHERE user_id NOT IN (SELECT id FROM users)"))
    connection.execute(text("DELETE FROM wrong_book_items WHERE user_id NOT IN (SELECT id FROM users)"))
    connection.execute(text("DELETE FROM comments WHERE user_id NOT IN (SELECT id FROM users)"))
    connection.execute(text("DELETE FROM comments WHERE parent_id IS NOT NULL AND parent_id NOT IN (SELECT id FROM comments)"))
    connection.execute(text("DELETE FROM comment_likes WHERE user_id NOT IN (SELECT id FROM users)"))
    connection.execute(text("DELETE FROM comment_likes WHERE comment_id NOT IN (SELECT id FROM comments)"))


def finalize_sqlite_schema(connection) -> None:
    # 先确保新增列和孤儿数据清理都完成，再重建表并补回当前代码依赖的索引。
    sqlite_rebuild_user_question_tags_table(connection)
    sqlite_rebuild_wrong_book_items_table(connection)
    connection.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_questions_question_uid ON questions(question_uid)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_user_question_tags_question_uid ON user_question_tags(question_uid)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_wrong_book_items_question_uid ON wrong_book_items(question_uid)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_user_answer_submissions_question_uid ON user_answer_submissions(question_uid)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_comments_question_uid ON comments(question_uid)"))
