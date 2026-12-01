"""Unit tests for the Telegram notifier formatter and sender."""

import asyncio
from datetime import date
from types import SimpleNamespace

from telegram.constants import ParseMode
from telegram.error import TelegramError

from misty.models import ApodEntry
from misty.notifier import (
    clean_explanation_html,
    format_apod_caption,
    format_apod_explanation,
    sanitize_telegram_html,
    send_apod_message,
)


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


def test_sanitize_telegram_html_preserves_allowed_tags_and_links() -> None:
    raw = (
        '<p>Hello <strong>world</strong> &amp; <em>stars</em> '
        '<a href="https://nasa.gov?a=1&b=2">NASA</a> '
        '<span class="x">ignored</span></p><br><b>Unclosed'
    )
    sanitized = sanitize_telegram_html(raw)

    assert "<strong>world</strong>" in sanitized
    assert "<em>stars</em>" in sanitized
    assert '<a href="https://nasa.gov?a=1&amp;b=2">NASA</a>' in sanitized
    assert "<span" not in sanitized
    assert "<p>" not in sanitized
    assert "&amp; <em>stars</em>" in sanitized
    assert sanitized.endswith("<b>Unclosed</b>")


def test_clean_explanation_html_removes_prefix_and_tomorrows_picture() -> None:
    raw = (
        "<strong>Explanation:</strong> Where did all the <i>stars</i> go?"
        "<p>Tomorrow's picture: something else</p>"
    )
    cleaned = clean_explanation_html(raw)

    assert not cleaned.startswith("Explanation:")
    assert "Where did all the <i>stars</i> go?" == cleaned
    assert "Tomorrow's picture" not in cleaned


def test_format_apod_caption_includes_metadata_and_omits_missing_fields() -> None:
    entry = ApodEntry(
        apod_date=date(2026, 11, 29),
        title="Barnard 68: Dark Molecular Cloud",
        media_type="image",
        copyright='<a href="https://www.eso.org/">ESO</a>',
        alt_text="A dark comma-shaped cloud.",
    )
    caption = format_apod_caption(entry)

    assert "<b>NASA APOD</b>" in caption
    assert "<b>Barnard 68: Dark Molecular Cloud</b>" in caption
    assert "<i>29 November 2026</i>" in caption
    assert '📷 <b>Credit:</b> <a href="https://www.eso.org/">ESO</a>' in caption
    assert "🖼️ <i>A dark comma-shaped cloud.</i>" in caption

    minimal = ApodEntry(apod_date=date(2026, 11, 29), title="Minimal")
    minimal_caption = format_apod_caption(minimal)
    assert "📷" not in minimal_caption
    assert "🖼️" not in minimal_caption


def test_format_apod_explanation_adds_original_nasa_link() -> None:
    entry = ApodEntry(
        apod_date=date(2026, 11, 29),
        title="Barnard 68",
        explanation="<strong>Explanation:</strong> Dark dust <a href='https://nasa.gov'>cloud</a>.",
        permalink="https://science.nasa.gov/image-article/b68/",
    )
    text = format_apod_explanation(entry)

    assert "Dark dust" in text
    assert '<a href="https://nasa.gov">cloud</a>' in text
    assert '<a href="https://science.nasa.gov/image-article/b68/">View original APOD on NASA</a>' in text


def test_send_apod_message_sends_photo_and_explanation_as_html() -> None:
    bot = FakeBot()
    entry = ApodEntry(
        apod_date=date(2026, 11, 29),
        title="Barnard 68",
        explanation="<strong>Explanation:</strong> Short explanation.",
        media_type="image",
        permalink="https://science.nasa.gov/apod/b68",
        hdurl="https://assets.science.nasa.gov/b68.jpg",
    )

    msg_id = asyncio.run(send_apod_message(bot, 12345, entry))

    assert msg_id == 101
    assert [c[0] for c in bot.calls] == ["send_photo", "send_message"]
    assert bot.calls[0][1]["parse_mode"] == ParseMode.HTML
    assert bot.calls[1][1]["parse_mode"] == ParseMode.HTML
    assert "View original APOD on NASA" in bot.calls[1][1]["text"]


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
    assert bot.calls[1][1]["parse_mode"] == ParseMode.HTML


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
