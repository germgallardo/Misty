"""Reusable Telegram message sender for Misty."""

import asyncio
import html
import logging
import re

from telegram import Bot
from telegram.error import TelegramError

from misty.models import ApodEntry

logger = logging.getLogger(__name__)

TELEGRAM_CAPTION_LIMIT = 1024
TELEGRAM_MESSAGE_LIMIT = 4096
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"[ \t]+")


def strip_html(text: str) -> str:
    """Remove HTML tags and unescape entities into clean plain text."""
    without_tags = _HTML_TAG_RE.sub("", text)
    unescaped = html.unescape(without_tags)
    return _WHITESPACE_RE.sub(" ", unescaped).strip()


def format_apod_header(entry: ApodEntry) -> str:
    """Format the title, date, and optional copyright line."""
    lines = [entry.title, f"Date: {entry.apod_date.isoformat()}"]
    if entry.copyright:
        clean_copyright = strip_html(entry.copyright)
        if clean_copyright:
            lines.append(f"Credit: {clean_copyright}")
    return "\n".join(lines)


def format_apod_text(entry: ApodEntry) -> str:
    """Format the full APOD message (header, explanation, and permalink)."""
    parts = [format_apod_header(entry)]
    if entry.explanation:
        clean_explanation = strip_html(entry.explanation)
        if clean_explanation:
            parts.append(clean_explanation)
    if entry.permalink:
        parts.append(entry.permalink)
    return "\n\n".join(parts)


async def send_apod_message(bot: Bot, chat_id: int, entry: ApodEntry) -> int:
    """Send an APOD entry to Telegram and return the primary message_id.

    Images are sent with send_photo; videos try send_video and fall back to a
    text message with the link if Telegram rejects the video URL.
    """
    full_text = format_apod_text(entry)
    header = format_apod_header(entry)

    if entry.media_type == "image" and entry.hdurl:
        try:
            if len(full_text) <= TELEGRAM_CAPTION_LIMIT:
                msg = await bot.send_photo(
                    chat_id=chat_id,
                    photo=entry.hdurl,
                    caption=full_text,
                )
                return msg.message_id

            msg = await bot.send_photo(
                chat_id=chat_id,
                photo=entry.hdurl,
                caption=header[:TELEGRAM_CAPTION_LIMIT],
            )
            details = "\n\n".join(
                part
                for part in (
                    strip_html(entry.explanation) if entry.explanation else "",
                    entry.permalink or "",
                )
                if part
            )
            if details:
                await bot.send_message(
                    chat_id=chat_id,
                    text=details[:TELEGRAM_MESSAGE_LIMIT],
                )
            return msg.message_id
        except TelegramError as exc:
            logger.warning("send_photo failed (%s); falling back to text message.", exc)

    if entry.media_type == "video":
        video_url = entry.hdurl or entry.permalink
        if video_url:
            try:
                if len(full_text) <= TELEGRAM_CAPTION_LIMIT:
                    msg = await bot.send_video(
                        chat_id=chat_id,
                        video=video_url,
                        caption=full_text,
                    )
                    return msg.message_id

                msg = await bot.send_video(
                    chat_id=chat_id,
                    video=video_url,
                    caption=header[:TELEGRAM_CAPTION_LIMIT],
                )
                details = strip_html(entry.explanation) if entry.explanation else ""
                if details:
                    await bot.send_message(
                        chat_id=chat_id,
                        text=details[:TELEGRAM_MESSAGE_LIMIT],
                    )
                return msg.message_id
            except TelegramError as exc:
                logger.info("send_video unsupported (%s); sending link message.", exc)

    msg = await bot.send_message(
        chat_id=chat_id,
        text=full_text[:TELEGRAM_MESSAGE_LIMIT],
    )
    return msg.message_id


def send_apod_sync(bot_token: str, chat_id: int, entry: ApodEntry) -> int:
    """Synchronous wrapper to send an APOD entry from CLI/batch scripts."""

    async def _send() -> int:
        async with Bot(token=bot_token) as bot:
            return await send_apod_message(bot, chat_id, entry)

    return asyncio.run(_send())
