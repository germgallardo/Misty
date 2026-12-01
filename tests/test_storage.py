"""Tests for SQL schema and PostgreSQL storage helpers."""

from datetime import date
import os

from dotenv import load_dotenv
import psycopg
import pytest

from misty.models import ApodEntry
from misty.storage import (
    DEFAULT_SCHEMA_PATH,
    check_connection,
    get_apod_entry,
    get_connection,
    init_schema,
    mark_daily_sent,
    mark_manual_sent,
    record_apod_request,
    save_apod_entry,
    table_exists,
)


def _get_test_database_url() -> str:
    load_dotenv()
    return os.getenv(
        "DATABASE_URL",
        "postgresql://misty:misty_dev_password@localhost:5432/misty",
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


def test_schema_file_contains_expected_apod_tables_and_columns() -> None:
    sql = DEFAULT_SCHEMA_PATH.read_text(encoding="utf-8")

    expected_fragments = [
        "CREATE TABLE IF NOT EXISTS apod_entries",
        "apod_date DATE PRIMARY KEY",
        "request_count INTEGER NOT NULL DEFAULT 0",
        "last_requested_at TIMESTAMPTZ",
        "last_sent_at TIMESTAMPTZ",
        "daily_sent_at TIMESTAMPTZ",
        "telegram_message_id BIGINT",
        "CREATE TABLE IF NOT EXISTS apod_requests",
        "REFERENCES apod_entries(apod_date)",
        "CHECK (source IN ('telegram', 'cli', 'daily'))",
    ]
    for fragment in expected_fragments:
        assert fragment in sql


def test_live_postgres_connection_and_schema() -> None:
    database_url = _get_test_database_url()
    try:
        assert check_connection(database_url) is True
    except psycopg.OperationalError as exc:
        pytest.skip(f"PostgreSQL is not reachable yet: {exc}")

    init_schema(database_url)
    assert table_exists(database_url, "articles") is True
    assert table_exists(database_url, "apod_entries") is True
    assert table_exists(database_url, "apod_requests") is True


def test_live_apod_persistence_requests_and_sent_flags() -> None:
    database_url = _get_test_database_url()
    try:
        check_connection(database_url)
    except psycopg.OperationalError as exc:
        pytest.skip(f"PostgreSQL is not reachable yet: {exc}")

    init_schema(database_url)
    test_date = date(1995, 6, 16)
    entry = ApodEntry(
        apod_date=test_date,
        title="Test APOD Entry",
        explanation="Test explanation",
        media_type="image",
        permalink="https://science.nasa.gov/image-article/test/",
        hdurl="https://assets.science.nasa.gov/dynamicimage/test_hd.jpg",
        copyright="NASA",
        alt_text="Test alt text",
    )

    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM apod_entries WHERE apod_date = %s;", (test_date,))
        conn.commit()

    try:
        assert save_apod_entry(database_url, entry) is True
        assert save_apod_entry(database_url, entry) is False

        record_apod_request(database_url, test_date, entry.title, source="telegram")
        record_apod_request(database_url, test_date, entry.title, source="cli")

        stored = get_apod_entry(database_url, test_date)
        assert stored is not None
        assert stored.request_count == 2
        assert stored.last_requested_at is not None
        assert stored.daily_sent_at is None
        assert stored.last_sent_at is None

        mark_manual_sent(database_url, test_date)
        after_manual = get_apod_entry(database_url, test_date)
        assert after_manual is not None
        assert after_manual.last_sent_at is not None
        assert after_manual.daily_sent_at is None
        assert after_manual.telegram_message_id is None

        mark_daily_sent(database_url, test_date, telegram_message_id=999001)
        after_daily = get_apod_entry(database_url, test_date)
        assert after_daily is not None
        assert after_daily.daily_sent_at is not None
        assert after_daily.telegram_message_id == 999001

        with get_connection(database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT source FROM apod_requests WHERE apod_date = %s ORDER BY id;",
                    (test_date,),
                )
                sources = [row[0] for row in cur.fetchall()]
        assert sources == ["telegram", "cli"]
    finally:
        with get_connection(database_url) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM apod_entries WHERE apod_date = %s;", (test_date,))
            conn.commit()
