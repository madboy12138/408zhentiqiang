from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

import psycopg
from psycopg import sql
from langgraph.checkpoint.postgres import PostgresSaver

from app.core.config import settings
from app.db.session import build_sync_database_url


def _to_psycopg_url(database_url: str) -> str:
    sync_url = build_sync_database_url(database_url)
    return sync_url.replace("postgresql+psycopg://", "postgresql://", 1)


def build_checkpoint_conn_string(database_url: str, *, schema: str) -> str:
    parts = urlsplit(_to_psycopg_url(database_url))
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query["options"] = f"-c search_path={schema},public"
    encoded_query = urlencode(query, quote_via=quote)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, encoded_query, parts.fragment))


def ensure_checkpoint_schema(database_url: str | None = None, *, schema: str | None = None) -> None:
    target_url = _to_psycopg_url(database_url or settings.database_url)
    target_schema = schema or settings.langgraph_checkpoint_schema
    with psycopg.connect(target_url, autocommit=True) as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(target_schema)))


@contextmanager
def open_checkpointer(
    database_url: str | None = None,
    *,
    schema: str | None = None,
    setup: bool = True,
) -> Iterator[PostgresSaver]:
    target_url = database_url or settings.database_url
    target_schema = schema or settings.langgraph_checkpoint_schema
    ensure_checkpoint_schema(target_url, schema=target_schema)
    conn_string = build_checkpoint_conn_string(target_url, schema=target_schema)
    with PostgresSaver.from_conn_string(conn_string) as checkpointer:
        if setup:
            checkpointer.setup()
        yield checkpointer
