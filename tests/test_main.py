"""Unit tests for the daily APOD pipeline orchestrator and CLI."""

from datetime import date, datetime, timezone

import pytest
from telegram.error import TelegramError

from misty.config import Settings
from misty.main import get_or_fetch_apod, main, run_daily_apod
from misty.models import ApodEntry


def test_get_or_fetch_apod_uses_cache_without_calling_nasa(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cached = ApodEntry(apod_date=date(2026, 1, 1), title="Cached APOD")
    nasa_called = False

    def fake_get(database_url: str, apod_date: date):
        return cached

    def fake_fetch(*args, **kwargs):
        nonlocal nasa_called
        nasa_called = True
        return cached

    monkeypatch.setattr("misty.main.get_apod_entry", fake_get)
    monkeypatch.setattr("misty.main.fetch_apod", fake_fetch)

    result = get_or_fetch_apod("postgresql://localhost/test", target_date=date(2026, 1, 1))

    assert result == cached
    assert nasa_called is False


def test_get_or_fetch_apod_fetches_from_nasa_when_not_cached(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fetched = ApodEntry(apod_date=date(2026, 1, 1), title="Fresh APOD")
    calls: list[str] = []

    monkeypatch.setattr(
        "misty.main.get_apod_entry",
        lambda db, d: fetched if "save" in calls else None,
    )
    monkeypatch.setattr(
        "misty.main.fetch_apod",
        lambda target_date=None: calls.append(f"fetch:{target_date}") or fetched,
    )
    monkeypatch.setattr(
        "misty.main.save_apod_entry",
        lambda db, entry: calls.append(f"save:{entry.apod_date}") or True,
    )

    result = get_or_fetch_apod("postgresql://localhost/test", target_date=date(2026, 1, 1))

    assert result == fetched
    assert calls == ["fetch:2026-01-01", "save:2026-01-01"]


def test_run_daily_apod_manual_cli_records_cli_without_telegram(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry = ApodEntry(apod_date=date(2026, 11, 28), title="Test Nebula")
    calls: list[str] = []

    monkeypatch.setattr("misty.main.init_schema", lambda db: calls.append("init"))
    monkeypatch.setattr(
        "misty.main.get_or_fetch_apod",
        lambda db, target_date=None: calls.append(f"resolve:{target_date}") or entry,
    )
    monkeypatch.setattr(
        "misty.main.record_apod_request",
        lambda db, d, t, source: calls.append(f"record:{d}:{source}"),
    )
    monkeypatch.setattr(
        "misty.main.send_apod_sync",
        lambda *args: calls.append("send") or 1,
    )

    settings = Settings(database_url="postgresql://localhost/test")
    result = run_daily_apod(settings, target_date=date(2026, 11, 28))

    assert result is True
    assert calls == ["init", "resolve:2026-11-28", "record:2026-11-28:cli"]


def test_run_daily_apod_sends_and_marks_daily_when_unsent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry = ApodEntry(apod_date=date(2026, 11, 29), title="Today APOD", daily_sent_at=None)
    calls: list[str] = []

    monkeypatch.setattr("misty.main.init_schema", lambda db: calls.append("init"))
    monkeypatch.setattr("misty.main.get_or_fetch_apod", lambda db, target_date=None: entry)
    monkeypatch.setattr(
        "misty.main.record_apod_request",
        lambda db, d, t, source: calls.append(f"record:{source}"),
    )
    monkeypatch.setattr(
        "misty.main.send_apod_sync",
        lambda token, chat_id, e: calls.append(f"send:{chat_id}") or 555,
    )
    monkeypatch.setattr(
        "misty.main.mark_daily_sent",
        lambda db, d, msg_id: calls.append(f"mark_daily:{d}:{msg_id}"),
    )

    settings = Settings(
        database_url="postgresql://localhost/test",
        telegram_bot_token="tok",
        telegram_chat_id=111,
    )
    result = run_daily_apod(settings, target_date=None)

    assert result is True
    assert calls == ["init", "record:daily", "send:111", "mark_daily:2026-11-29:555"]


def test_run_daily_apod_skips_when_already_sent_today(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    already_sent = ApodEntry(
        apod_date=date(2026, 11, 29),
        title="Today APOD",
        daily_sent_at=datetime.now(timezone.utc),
    )
    calls: list[str] = []

    monkeypatch.setattr("misty.main.init_schema", lambda db: None)
    monkeypatch.setattr("misty.main.get_or_fetch_apod", lambda db, target_date=None: already_sent)
    monkeypatch.setattr("misty.main.record_apod_request", lambda *a, **k: calls.append("record"))
    monkeypatch.setattr("misty.main.send_apod_sync", lambda *a, **k: calls.append("send"))

    settings = Settings(
        database_url="postgresql://localhost/test",
        telegram_bot_token="tok",
        telegram_chat_id=111,
    )
    result = run_daily_apod(settings, target_date=None)

    assert result is False
    assert calls == []


def test_run_daily_apod_does_not_mark_sent_when_telegram_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry = ApodEntry(apod_date=date(2026, 11, 29), title="Today APOD", daily_sent_at=None)
    marked = False

    monkeypatch.setattr("misty.main.init_schema", lambda db: None)
    monkeypatch.setattr("misty.main.get_or_fetch_apod", lambda db, target_date=None: entry)
    monkeypatch.setattr("misty.main.record_apod_request", lambda *a, **k: None)

    def failing_send(*args):
        raise TelegramError("network timeout")

    def mark_called(*args):
        nonlocal marked
        marked = True

    monkeypatch.setattr("misty.main.send_apod_sync", failing_send)
    monkeypatch.setattr("misty.main.mark_daily_sent", mark_called)

    settings = Settings(
        database_url="postgresql://localhost/test",
        telegram_bot_token="tok",
        telegram_chat_id=111,
    )

    with pytest.raises(TelegramError, match="network timeout"):
        run_daily_apod(settings, target_date=None)

    assert marked is False


@pytest.mark.parametrize(
    ("argv", "expected_date"),
    [
        ([], None),
        (["--date", "260101"], date(2026, 1, 1)),
        (["--date", "2026-01-01"], date(2026, 1, 1)),
    ],
)
def test_main_cli_parses_date_option(
    monkeypatch: pytest.MonkeyPatch,
    argv: list[str],
    expected_date: date | None,
) -> None:
    seen_dates: list[date | None] = []

    monkeypatch.setattr(
        "misty.main.load_settings",
        lambda: Settings(database_url="postgresql://localhost/test"),
    )
    monkeypatch.setattr(
        "misty.main.run_daily_apod",
        lambda settings, target_date=None: seen_dates.append(target_date) or True,
    )

    exit_code = main(argv)

    assert exit_code == 0
    assert seen_dates == [expected_date]


def test_main_cli_returns_error_on_invalid_date() -> None:
    assert main(["--date", "invalid-date"]) == 1
