"""PostgreSQL connection, schema management, and persistence helpers."""

from datetime import date
from pathlib import Path

import psycopg

from misty.models import ApodEntry

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"
VALID_REQUEST_SOURCES = ("telegram", "cli", "daily")


def get_connection(database_url: str) -> psycopg.Connection:
    """Open and return a new PostgreSQL connection."""
    return psycopg.connect(database_url)


def check_connection(database_url: str) -> bool:
    """Return True if PostgreSQL responds to a basic SELECT 1 query."""
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
            row = cur.fetchone()
            return row == (1,)


def init_schema(
    database_url: str,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
) -> None:
    """Execute the SQL schema file idempotently against PostgreSQL."""
    sql = schema_path.read_text(encoding="utf-8")
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()


def table_exists(database_url: str, table_name: str = "articles") -> bool:
    """Return True if the given table exists in the public schema."""
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass(%s);", (f"public.{table_name}",))
            row = cur.fetchone()
            return row is not None and row[0] is not None


def get_apod_entry(database_url: str, apod_date: date) -> ApodEntry | None:
    """Fetch a stored APOD entry by date, or return None if not found."""
    sql = """
        SELECT
            apod_date,
            title,
            explanation,
            media_type,
            permalink,
            hdurl,
            copyright,
            alt_text,
            fetched_at,
            request_count,
            last_requested_at,
            last_sent_at,
            daily_sent_at,
            telegram_message_id,
            rating,
            is_favorite
        FROM apod_entries
        WHERE apod_date = %s;
    """
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (apod_date,))
            row = cur.fetchone()
    if row is None:
        return None
    return ApodEntry(
        apod_date=row[0],
        title=row[1],
        explanation=row[2],
        media_type=row[3],
        permalink=row[4],
        hdurl=row[5],
        copyright=row[6],
        alt_text=row[7],
        fetched_at=row[8],
        request_count=row[9],
        last_requested_at=row[10],
        last_sent_at=row[11],
        daily_sent_at=row[12],
        telegram_message_id=row[13],
        rating=row[14],
        is_favorite=row[15],
    )


def save_apod_entry(database_url: str, entry: ApodEntry) -> bool:
    """Insert an APOD entry, skipping duplicates by apod_date.

    Returns:
        True if a new row was inserted, False if that date already existed.
    """
    sql = """
        INSERT INTO apod_entries (
            apod_date,
            title,
            explanation,
            media_type,
            permalink,
            hdurl,
            copyright,
            alt_text
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (apod_date) DO NOTHING
        RETURNING apod_date;
    """
    params = (
        entry.apod_date,
        entry.title,
        entry.explanation,
        entry.media_type,
        entry.permalink,
        entry.hdurl,
        entry.copyright,
        entry.alt_text,
    )
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            inserted = cur.fetchone() is not None
        conn.commit()
    return inserted


def record_apod_request(
    database_url: str,
    apod_date: date,
    title: str,
    source: str,
) -> None:
    """Increment request_count, update last_requested_at, and insert into apod_requests.

    Runs inside a single PostgreSQL transaction so counters and history stay in sync.
    """
    if source not in VALID_REQUEST_SOURCES:
        raise ValueError(f"Invalid request source {source!r}. Expected one of {VALID_REQUEST_SOURCES}.")

    update_sql = """
        UPDATE apod_entries
        SET request_count = request_count + 1,
            last_requested_at = NOW()
        WHERE apod_date = %s;
    """
    insert_sql = """
        INSERT INTO apod_requests (apod_date, title, source)
        VALUES (%s, %s, %s);
    """
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(update_sql, (apod_date,))
            cur.execute(insert_sql, (apod_date, title, source))
        conn.commit()


def mark_manual_sent(database_url: str, apod_date: date) -> None:
    """Update last_sent_at after a successful manual Telegram delivery."""
    sql = """
        UPDATE apod_entries
        SET last_sent_at = NOW()
        WHERE apod_date = %s;
    """
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (apod_date,))
        conn.commit()


def mark_daily_sent(
    database_url: str,
    apod_date: date,
    telegram_message_id: int,
) -> None:
    """Update daily_sent_at, last_sent_at, and telegram_message_id after daily delivery."""
    sql = """
        UPDATE apod_entries
        SET daily_sent_at = NOW(),
            last_sent_at = NOW(),
            telegram_message_id = %s
        WHERE apod_date = %s;
    """
    with get_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (telegram_message_id, apod_date))
        conn.commit()


if __name__ == "__main__":
    from misty.config import load_settings

    settings = load_settings()
    init_schema(settings.database_url)
    ok = check_connection(settings.database_url)
    has_articles = table_exists(settings.database_url, "articles")
    has_apod = table_exists(settings.database_url, "apod_entries")
    has_requests = table_exists(settings.database_url, "apod_requests")
    print(f"PostgreSQL connection OK: {ok}")
    print(f"Table 'articles' exists: {has_articles}")
    print(f"Table 'apod_entries' exists: {has_apod}")
    print(f"Table 'apod_requests' exists: {has_requests}")
