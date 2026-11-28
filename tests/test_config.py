"""Unit tests for configuration loading."""

import pytest

from misty.config import load_settings


def test_load_settings_reads_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/misty")

    settings = load_settings()

    assert settings.database_url == "postgresql://user:pass@localhost:5432/misty"


def test_load_settings_raises_when_database_url_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="DATABASE_URL"):
        load_settings(dotenv_path=str(empty_env))
