"""Unit tests for Telegram bot authorization and command handlers."""

import asyncio
from datetime import date
from types import SimpleNamespace

import pytest

from misty.bot import handle_apod, handle_start, is_authorized
from misty.config import Settings
from misty.models import ApodEntry


def _make_update(chat_id: int) -> tuple[SimpleNamespace, list[str]]:
    replies: list[str] = []

    async def reply_text(text: str) -> None:
        replies.append(text)

    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=chat_id),
        message=SimpleNamespace(reply_text=reply_text),
    )
    return update, replies


def _make_context(settings: Settings, args: list[str] | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        bot=object(),
        bot_data={"settings": settings},
        args=args or [],
    )


def test_is_authorized_checks_exact_chat_id() -> None:
    update_ok, _ = _make_update(111)
    update_bad, _ = _make_update(999)

    assert is_authorized(update_ok, 111) is True
    assert is_authorized(update_bad, 111) is False


def test_unauthorized_chat_is_ignored_on_start_and_apod(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        database_url="postgresql://localhost/test",
        telegram_bot_token="tok",
        telegram_chat_id=111,
    )
    called = False

    def should_not_be_called(*args, **kwargs):
        nonlocal called
        called = True

    monkeypatch.setattr("misty.bot.get_or_fetch_apod", should_not_be_called)
    monkeypatch.setattr("misty.bot.record_apod_request", should_not_be_called)

    update_bad, replies = _make_update(999)
    ctx = _make_context(settings)

    asyncio.run(handle_start(update_bad, ctx))
    asyncio.run(handle_apod(update_bad, ctx))

    assert replies == []
    assert called is False


def test_authorized_start_sends_welcome_message() -> None:
    settings = Settings(
        database_url="postgresql://localhost/test",
        telegram_bot_token="tok",
        telegram_chat_id=111,
    )
    update_ok, replies = _make_update(111)
    ctx = _make_context(settings)

    asyncio.run(handle_start(update_ok, ctx))

    assert len(replies) == 1
    assert "/apod" in replies[0]


@pytest.mark.parametrize(
    ("args", "expected_date"),
    [
        ([], None),
        (["260101"], date(2026, 1, 1)),
        (["2026-01-01"], date(2026, 1, 1)),
    ],
)
def test_authorized_apod_fetches_records_sends_and_marks_manual(
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    expected_date: date | None,
) -> None:
    settings = Settings(
        database_url="postgresql://localhost/test",
        telegram_bot_token="tok",
        telegram_chat_id=111,
    )
    events: list[str] = []
    sample_entry = ApodEntry(apod_date=date(2026, 1, 1), title="Auroral Corona")

    def fake_get_or_fetch(database_url: str, target_date: date | None = None) -> ApodEntry:
        events.append(f"get:{target_date}")
        return sample_entry

    def fake_record(database_url: str, apod_date: date, title: str, source: str) -> None:
        events.append(f"record:{apod_date}:{source}")

    async def fake_send(bot, chat_id: int, entry: ApodEntry) -> int:
        events.append(f"send:{chat_id}:{entry.apod_date}")
        return 777

    def fake_mark_manual(database_url: str, apod_date: date) -> None:
        events.append(f"mark_manual:{apod_date}")

    monkeypatch.setattr("misty.bot.get_or_fetch_apod", fake_get_or_fetch)
    monkeypatch.setattr("misty.bot.record_apod_request", fake_record)
    monkeypatch.setattr("misty.bot.send_apod_message", fake_send)
    monkeypatch.setattr("misty.bot.mark_manual_sent", fake_mark_manual)

    update_ok, replies = _make_update(111)
    ctx = _make_context(settings, args=args)

    asyncio.run(handle_apod(update_ok, ctx))

    assert replies == []
    assert events == [
        f"get:{expected_date}",
        "record:2026-01-01:telegram",
        "send:111:2026-01-01",
        "mark_manual:2026-01-01",
    ]


def test_authorized_apod_rejects_invalid_date_format(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        database_url="postgresql://localhost/test",
        telegram_bot_token="tok",
        telegram_chat_id=111,
    )
    called = False

    def should_not_be_called(*args, **kwargs):
        nonlocal called
        called = True

    monkeypatch.setattr("misty.bot.get_or_fetch_apod", should_not_be_called)

    update_ok, replies = _make_update(111)
    ctx = _make_context(settings, args=["bad-date"])

    asyncio.run(handle_apod(update_ok, ctx))

    assert len(replies) == 1
    assert "Formato de fecha invalido" in replies[0]
    assert called is False
