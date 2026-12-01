"""Reusable Telegram message formatter and sender for Misty."""

import asyncio
import html
from html.parser import HTMLParser
import logging
import re

from telegram import Bot
from telegram.constants import ParseMode
from telegram.error import TelegramError

from misty.models import ApodEntry

logger = logging.getLogger(__name__)

TELEGRAM_CAPTION_LIMIT = 1024
TELEGRAM_MESSAGE_LIMIT = 4096

_ALLOWED_TAGS = frozenset({"b", "strong", "i", "em", "u", "s", "code", "pre", "a"})
_BREAK_TAGS = frozenset({"p", "br", "div", "li"})
_EXPLANATION_PREFIX_RE = re.compile(
    r"^\s*(?:<(?:b|strong)>\s*)?Explanation:\s*(?:</(?:b|strong)>\s*)?",
    re.IGNORECASE,
)
_TOMORROW_SECTION_RE = re.compile(
    r"\s*(?:<(?:b|strong)>\s*)?Tomorrow(?:'|&#39;|&rsquo;)?s\s+picture:.*$",
    re.IGNORECASE | re.DOTALL,
)
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


class _TelegramHtmlSanitizer(HTMLParser):
    """Convert arbitrary HTML into Telegram-safe HTML, preserving formatting and links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._open_tags: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in _BREAK_TAGS:
            self._parts.append("\n" if tag_lower == "br" else "\n\n")
            return
        if tag_lower not in _ALLOWED_TAGS:
            return
        if tag_lower == "a":
            href = dict(attrs).get("href")
            if not href:
                return
            safe_href = html.escape(href.strip(), quote=True)
            self._parts.append(f'<a href="{safe_href}">')
            self._open_tags.append("a")
            return

        self._parts.append(f"<{tag_lower}>")
        self._open_tags.append(tag_lower)

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower in _BREAK_TAGS:
            if tag_lower != "br":
                self._parts.append("\n\n")
            return
        if tag_lower in self._open_tags:
            while self._open_tags:
                top = self._open_tags.pop()
                self._parts.append(f"</{top}>")
                if top == tag_lower:
                    break

    def handle_data(self, data: str) -> None:
        self._parts.append(html.escape(data, quote=False))

    def get_html(self) -> str:
        while self._open_tags:
            top = self._open_tags.pop()
            self._parts.append(f"</{top}>")
        joined = "".join(self._parts)
        return _MULTI_NEWLINE_RE.sub("\n\n", joined).strip()


def sanitize_telegram_html(raw_html: str) -> str:
    """Sanitize HTML into valid Telegram HTML keeping bold, italic, and links."""
    sanitizer = _TelegramHtmlSanitizer()
    sanitizer.feed(raw_html)
    sanitizer.close()
    return sanitizer.get_html()


def clean_explanation_html(raw_explanation: str) -> str:
    """Remove NASA boilerplate headers/footers and sanitize explanation for Telegram."""
    without_prefix = _EXPLANATION_PREFIX_RE.sub("", raw_explanation.strip(), count=1)
    without_tomorrow = _TOMORROW_SECTION_RE.sub("", without_prefix)
    return sanitize_telegram_html(without_tomorrow)


def format_readable_date(entry: ApodEntry) -> str:
    """Format apod_date as e.g. '29 November 2026'."""
    return f"{entry.apod_date.day} {entry.apod_date.strftime('%B %Y')}"


def format_apod_caption(entry: ApodEntry) -> str:
    """Format the primary media caption (header, title, date, credit, alt text)."""
    lines = [
        "💫 <b>NASA APOD</b>",
        "",
        f"<b>{html.escape(entry.title, quote=False)}</b>",
        f"<i>{html.escape(format_readable_date(entry), quote=False)}</i>",
    ]
    if entry.copyright:
        clean_credit = sanitize_telegram_html(entry.copyright)
        if clean_credit:
            lines.append("")
            lines.append(f"© <b>Credit:</b> {clean_credit}")
    if entry.alt_text:
        clean_alt = html.escape(entry.alt_text.strip(), quote=False)
        if clean_alt:
            lines.append(f"⭐ <i>{clean_alt}</i>")

    caption = "\n".join(lines)
    if len(caption) <= TELEGRAM_CAPTION_LIMIT:
        return caption

    # If alt_text pushes the caption past Telegram's 1024-char limit, drop alt_text cleanly.
    compact_lines = [line for line in lines if not line.startswith("🖼️ ")]
    compact_caption = "\n".join(compact_lines)
    if len(compact_caption) <= TELEGRAM_CAPTION_LIMIT:
        return compact_caption

    return html.escape(
        f"NASA APOD\n\n{entry.title}\n{format_readable_date(entry)}",
        quote=False,
    )[:TELEGRAM_CAPTION_LIMIT]


def format_apod_explanation(entry: ApodEntry) -> str:
    """Format the explanation message with the original NASA APOD link."""
    parts: list[str] = []
    if entry.explanation:
        cleaned = clean_explanation_html(entry.explanation)
        if cleaned:
            parts.append(cleaned)
    if entry.permalink:
        safe_url = html.escape(entry.permalink.strip(), quote=True)
        parts.append(f'🔗 <a href="{safe_url}">View APOD on NASA</a>')
    return "\n\n".join(parts)


async def _send_text_chunks(bot: Bot, chat_id: int, text: str) -> int:
    """Send HTML text in one or more messages respecting Telegram's 4096-char limit."""
    if len(text) <= TELEGRAM_MESSAGE_LIMIT:
        msg = await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        return msg.message_id

    # Split safely on paragraph boundaries; fall back to plain text if a single paragraph is huge.
    first_msg_id: int | None = None
    buffer = ""
    for paragraph in text.split("\n\n"):
        candidate = f"{buffer}\n\n{paragraph}" if buffer else paragraph
        if len(candidate) <= TELEGRAM_MESSAGE_LIMIT:
            buffer = candidate
            continue
        if buffer:
            msg = await bot.send_message(
                chat_id=chat_id,
                text=buffer,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
            if first_msg_id is None:
                first_msg_id = msg.message_id
        buffer = paragraph[:TELEGRAM_MESSAGE_LIMIT]

    if buffer:
        msg = await bot.send_message(
            chat_id=chat_id,
            text=buffer,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        if first_msg_id is None:
            first_msg_id = msg.message_id

    return first_msg_id or 0


async def send_apod_message(bot: Bot, chat_id: int, entry: ApodEntry) -> int:
    """Send an APOD entry to Telegram and return the primary message_id."""
    caption = format_apod_caption(entry)
    explanation_text = format_apod_explanation(entry)

    if entry.media_type == "image" and entry.hdurl:
        try:
            msg = await bot.send_photo(
                chat_id=chat_id,
                photo=entry.hdurl,
                caption=caption,
                parse_mode=ParseMode.HTML,
            )
            if explanation_text:
                await _send_text_chunks(bot, chat_id, explanation_text)
            return msg.message_id
        except TelegramError as exc:
            logger.warning("send_photo failed (%s); falling back to text message.", exc)

    if entry.media_type == "video":
        video_url = entry.hdurl or entry.permalink
        if video_url:
            try:
                msg = await bot.send_video(
                    chat_id=chat_id,
                    video=video_url,
                    caption=caption,
                    parse_mode=ParseMode.HTML,
                )
                if explanation_text:
                    await _send_text_chunks(bot, chat_id, explanation_text)
                return msg.message_id
            except TelegramError as exc:
                logger.info("send_video unsupported (%s); sending link message.", exc)

    combined = "\n\n".join(part for part in (caption, explanation_text) if part)
    return await _send_text_chunks(bot, chat_id, combined)


def send_apod_sync(bot_token: str, chat_id: int, entry: ApodEntry) -> int:
    """Synchronous wrapper to send an APOD entry from CLI/batch scripts."""

    async def _send() -> int:
        async with Bot(token=bot_token) as bot:
            return await send_apod_message(bot, chat_id, entry)

    return asyncio.run(_send())
