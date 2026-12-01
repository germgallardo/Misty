"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Runtime settings for Misty."""

    database_url: str
    nasa_api_key: str = "DEMO_KEY"
    telegram_bot_token: str | None = None
    telegram_chat_id: int | None = None


def load_settings(dotenv_path: str | None = None) -> Settings:
    """Load settings from a .env file (if present) and environment variables.

    Raises:
        ValueError: If DATABASE_URL is missing or TELEGRAM_CHAT_ID is not an integer.
    """
    load_dotenv(dotenv_path=dotenv_path)

    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise ValueError("DATABASE_URL environment variable is required.")

    nasa_api_key = os.getenv("NASA_API_KEY", "").strip() or "DEMO_KEY"
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip() or None

    raw_chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    telegram_chat_id: int | None = None
    if raw_chat_id:
        try:
            telegram_chat_id = int(raw_chat_id)
        except ValueError as exc:
            raise ValueError("TELEGRAM_CHAT_ID must be a valid integer.") from exc

    return Settings(
        database_url=database_url,
        nasa_api_key=nasa_api_key,
        telegram_bot_token=telegram_bot_token,
        telegram_chat_id=telegram_chat_id,
    )


def require_telegram_settings(settings: Settings) -> tuple[str, int]:
    """Return (bot_token, chat_id) or raise ValueError if Telegram is unconfigured."""
    if not settings.telegram_bot_token:
        raise ValueError("TELEGRAM_BOT_TOKEN environment variable is required.")
    if settings.telegram_chat_id is None:
        raise ValueError("TELEGRAM_CHAT_ID environment variable is required.")
    return settings.telegram_bot_token, settings.telegram_chat_id
