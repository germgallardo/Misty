"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Runtime settings for Misty."""

    database_url: str
    nasa_api_key: str = "DEMO_KEY"


def load_settings(dotenv_path: str | None = None) -> Settings:
    """Load settings from a .env file (if present) and environment variables.

    Raises:
        ValueError: If DATABASE_URL is missing or empty.
    """
    load_dotenv(dotenv_path=dotenv_path)

    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise ValueError("DATABASE_URL environment variable is required.")

    nasa_api_key = os.getenv("NASA_API_KEY", "").strip() or "DEMO_KEY"

    return Settings(
        database_url=database_url,
        nasa_api_key=nasa_api_key,
    )
