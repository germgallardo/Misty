"""Unit tests for configuration loading."""

import pytest

from misty.config import load_settings


def test_load_settings_reads_database_url_and_default_nasa_key(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/misty")
    monkeypatch.delenv("NASA_API_KEY", raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("", encoding="utf-8")

    settings = load_settings(dotenv_path=str(empty_env))

    assert settings.database_url == "postgresql://user:pass@localhost:5432/misty"
    assert settings.nasa_api_key == "DEMO_KEY"


def test_load_settings_reads_custom_nasa_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/misty")
    monkeypatch.setenv("NASA_API_KEY", "my-secret-nasa-key")

    settings = load_settings()

    assert settings.nasa_api_key == "my-secret-nasa-key"


def test_load_settings_raises_when_database_url_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="DATABASE_URL"):
        load_settings(dotenv_path=str(empty_env))
