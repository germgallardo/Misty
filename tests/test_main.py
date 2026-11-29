"""Unit tests for the daily APOD pipeline orchestrator and CLI."""

from datetime import date

import pytest

from misty.apod import ApodError
from misty.config import Settings
from misty.main import main, run_daily_apod
from misty.models import ApodEntry


def test_run_daily_apod_fetches_and_saves_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    expected_entry = ApodEntry(apod_date=date(2026, 11, 28), title="Test Nebula")
    calls: list[str] = []

    def fake_init_schema(database_url: str) -> None:
        calls.append(f"init:{database_url}")

    def fake_fetch_apod(target_date: date | None = None) -> ApodEntry:
        calls.append(f"fetch:{target_date}")
        return expected_entry

    def fake_save_apod_entry(database_url: str, entry: ApodEntry) -> bool:
        calls.append(f"save:{entry.apod_date}")
        return True

    monkeypatch.setattr("misty.main.init_schema", fake_init_schema)
    monkeypatch.setattr("misty.main.fetch_apod", fake_fetch_apod)
    monkeypatch.setattr("misty.main.save_apod_entry", fake_save_apod_entry)

    settings = Settings(database_url="postgresql://localhost/test", nasa_api_key="key123")
    inserted = run_daily_apod(settings, target_date=date(2026, 11, 28))

    assert inserted is True
    assert calls == [
        "init:postgresql://localhost/test",
        "fetch:2026-11-28",
        "save:2026-11-28",
    ]


def test_run_daily_apod_propagates_apod_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("misty.main.init_schema", lambda _: None)

    def fake_fetch_apod(*args, **kwargs):
        raise ApodError("API down")

    monkeypatch.setattr("misty.main.fetch_apod", fake_fetch_apod)

    settings = Settings(database_url="postgresql://localhost/test", nasa_api_key="key123")

    with pytest.raises(ApodError, match="API down"):
        run_daily_apod(settings)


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
        lambda: Settings(database_url="postgresql://localhost/test", nasa_api_key="key"),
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
