"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Runtime settings for Misty."""

    database_url: str


def load_settings(dotenv_path: str | None = None) -> Settings:
    """Load settings from a .env file (if present) and environment variables.

    Raises:
        ValueError: If DATABASE_URL is missing or empty.
    """
    load_dotenv(dotenv_path=dotenv_path)

    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise ValueError("DATABASE_URL environment variable is required.")

    return Settings(database_url=database_url)
