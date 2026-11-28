"""PostgreSQL connection and schema management using psycopg."""

from pathlib import Path

import psycopg

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"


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


if __name__ == "__main__":
    from misty.config import load_settings

    settings = load_settings()
    init_schema(settings.database_url)
    ok = check_connection(settings.database_url)
    has_articles = table_exists(settings.database_url, "articles")
    print(f"PostgreSQL connection OK: {ok}")
    print(f"Table 'articles' exists: {has_articles}")
