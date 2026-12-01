"""Unit tests for configuration loading."""

import pytest

from misty.config import Settings, load_settings, require_telegram_settings


def test_load_settings_reads_database_url_and_default_nasa_key(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/misty")
    monkeypatch.delenv("NASA_API_KEY", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("", encoding="utf-8")

    settings = load_settings(dotenv_path=str(empty_env))

    assert settings.database_url == "postgresql://user:pass@localhost:5432/misty"
    assert settings.nasa_api_key == "DEMO_KEY"
    assert settings.telegram_bot_token is None
    assert settings.telegram_chat_id is None


def test_load_settings_reads_custom_nasa_and_telegram_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/misty")
    monkeypatch.setenv("NASA_API_KEY", "my-secret-nasa-key")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "987654321")

    settings = load_settings()

    assert settings.nasa_api_key == "my-secret-nasa-key"
    assert settings.telegram_bot_token == "123:abc"
    assert settings.telegram_chat_id == 987654321


def test_load_settings_raises_when_database_url_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="DATABASE_URL"):
        load_settings(dotenv_path=str(empty_env))


def test_load_settings_raises_when_chat_id_not_integer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/misty")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "not-an-int")

    with pytest.raises(ValueError, match="TELEGRAM_CHAT_ID"):
        load_settings()


def test_require_telegram_settings_validates_presence() -> None:
    missing_token = Settings(database_url="postgresql://localhost/db", telegram_chat_id=123)
    with pytest.raises(ValueError, match="TELEGRAM_BOT_TOKEN"):
        require_telegram_settings(missing_token)

    missing_chat = Settings(database_url="postgresql://localhost/db", telegram_bot_token="tok")
    with pytest.raises(ValueError, match="TELEGRAM_CHAT_ID"):
        require_telegram_settings(missing_chat)

    valid = Settings(
        database_url="postgresql://localhost/db",
        telegram_bot_token="tok",
        telegram_chat_id=123,
    )
    assert require_telegram_settings(valid) == ("tok", 123)
