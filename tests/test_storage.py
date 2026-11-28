"""Tests for SQL schema and PostgreSQL storage helpers."""

import os

import psycopg
import pytest

from misty.storage import (
    DEFAULT_SCHEMA_PATH,
    check_connection,
    init_schema,
    table_exists,
)


def test_schema_file_contains_expected_articles_columns() -> None:
    sql = DEFAULT_SCHEMA_PATH.read_text(encoding="utf-8")

    expected_fragments = [
        "CREATE TABLE IF NOT EXISTS articles",
        "id BIGSERIAL PRIMARY KEY",
        "title TEXT NOT NULL",
        "url TEXT NOT NULL UNIQUE",
        "source TEXT NOT NULL",
        "status TEXT NOT NULL DEFAULT 'collected'",
        "published_at TIMESTAMPTZ",
        "collected_at TIMESTAMPTZ NOT NULL DEFAULT NOW()",
        "summary TEXT",
        "relevance_score SMALLINT",
        "sent_at TIMESTAMPTZ",
    ]
    for fragment in expected_fragments:
        assert fragment in sql


def test_live_postgres_connection_and_schema() -> None:
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql://misty:misty_dev_password@localhost:5432/misty",
    )
    try:
        assert check_connection(database_url) is True
    except psycopg.OperationalError as exc:
        pytest.skip(f"PostgreSQL is not reachable yet: {exc}")

    init_schema(database_url)
    assert table_exists(database_url, "articles") is True
