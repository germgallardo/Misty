"""Unit tests for the Telegram notifier module."""

import asyncio
from datetime import date
from types import SimpleNamespace

from telegram.error import TelegramError

from misty.models import ApodEntry
from misty.notifier import send_apod_message, strip_html


class FakeBot:
    def __init__(self, fail_photo: bool = False, fail_video: bool = False) -> None:
        self.fail_photo = fail_photo
        self.fail_video = fail_video
        self.calls: list[tuple[str, dict]] = []

    async def send_photo(self, **kwargs):
        self.calls.append(("send_photo", kwargs))
        if self.fail_photo:
            raise TelegramError("photo failed")
        return SimpleNamespace(message_id=101)

    async def send_video(self, **kwargs):
        self.calls.append(("send_video", kwargs))
        if self.fail_video:
            raise TelegramError("video unsupported")
        return SimpleNamespace(message_id=202)

    async def send_message(self, **kwargs):
        self.calls.append(("send_message", kwargs))
        return SimpleNamespace(message_id=303)


def test_strip_html_removes_tags_and_unescapes() -> None:
    raw = "<strong>Explanation:</strong> A &amp; B <a href='https://x.com'>link</a>"
    assert strip_html(raw) == "Explanation: A & B link"


def test_send_apod_message_sends_photo_with_short_caption() -> None:
    bot = FakeBot()
    entry = ApodEntry(
        apod_date=date(2026, 11, 29),
        title="Barnard 68",
        explanation="Short explanation.",
        media_type="image",
        permalink="https://science.nasa.gov/apod/b68",
        hdurl="https://assets.science.nasa.gov/b68.jpg",
    )

    msg_id = asyncio.run(send_apod_message(bot, 12345, entry))

    assert msg_id == 101
    assert [c[0] for c in bot.calls] == ["send_photo"]
    assert bot.calls[0][1]["photo"] == "https://assets.science.nasa.gov/b68.jpg"
    assert "Barnard 68" in bot.calls[0][1]["caption"]


def test_send_apod_message_splits_long_explanation_into_followup_message() -> None:
    bot = FakeBot()
    entry = ApodEntry(
        apod_date=date(2026, 11, 29),
        title="Long APOD",
        explanation="A" * 1200,
        media_type="image",
        permalink="https://science.nasa.gov/apod/long",
        hdurl="https://assets.science.nasa.gov/long.jpg",
    )

    msg_id = asyncio.run(send_apod_message(bot, 12345, entry))

    assert msg_id == 101
    assert [c[0] for c in bot.calls] == ["send_photo", "send_message"]
    assert len(bot.calls[0][1]["caption"]) <= 1024
    assert "A" * 100 in bot.calls[1][1]["text"]


def test_send_apod_message_falls_back_to_text_when_send_photo_fails() -> None:
    bot = FakeBot(fail_photo=True)
    entry = ApodEntry(
        apod_date=date(2026, 11, 29),
        title="Broken Image",
        explanation="Details.",
        media_type="image",
        permalink="https://science.nasa.gov/apod/broken",
        hdurl="https://assets.science.nasa.gov/broken.jpg",
    )

    msg_id = asyncio.run(send_apod_message(bot, 12345, entry))

    assert msg_id == 303
    assert [c[0] for c in bot.calls] == ["send_photo", "send_message"]


def test_send_apod_message_video_falls_back_to_link_on_telegram_error() -> None:
    bot = FakeBot(fail_video=True)
    entry = ApodEntry(
        apod_date=date(2026, 11, 28),
        title="Solar Flare",
        explanation="Video explanation.",
        media_type="video",
        permalink="https://www.youtube.com/watch?v=123",
    )

    msg_id = asyncio.run(send_apod_message(bot, 12345, entry))

    assert msg_id == 303
    assert [c[0] for c in bot.calls] == ["send_video", "send_message"]
    assert "https://www.youtube.com/watch?v=123" in bot.calls[1][1]["text"]
