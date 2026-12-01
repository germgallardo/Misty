"""Daily pipeline and CLI entry point for Misty."""

import argparse
from datetime import date
import logging
from typing import Sequence

from telegram.error import TelegramError

from misty.apod import ApodError, fetch_apod, parse_apod_date
from misty.config import Settings, load_settings, require_telegram_settings
from misty.models import ApodEntry
from misty.notifier import send_apod_sync
from misty.storage import (
    get_apod_entry,
    init_schema,
    mark_daily_sent,
    record_apod_request,
    save_apod_entry,
)

logger = logging.getLogger(__name__)


def get_or_fetch_apod(
    database_url: str,
    target_date: date | None = None,
) -> ApodEntry:
    """Return an APOD entry from PostgreSQL if cached, otherwise fetch from NASA and store it."""
    lookup_date = target_date if target_date is not None else date.today()
    cached = get_apod_entry(database_url, lookup_date)
    if cached is not None:
        logger.info("Using cached APOD entry for %s from PostgreSQL.", cached.apod_date)
        return cached

    entry = fetch_apod(target_date=target_date)
    save_apod_entry(database_url, entry)
    stored = get_apod_entry(database_url, entry.apod_date)
    return stored if stored is not None else entry


def run_daily_apod(settings: Settings, target_date: date | None = None) -> bool:
    """Run Misty from CLI: either manual fetch (--date) or daily Telegram delivery.

    Returns:
        True if an action (manual CLI fetch or daily Telegram send) was performed,
        False if the daily APOD was already sent today.
    """
    init_schema(settings.database_url)
    entry = get_or_fetch_apod(settings.database_url, target_date=target_date)

    if target_date is not None:
        record_apod_request(settings.database_url, entry.apod_date, entry.title, source="cli")
        logger.info("CLI request recorded for %s: %s", entry.apod_date, entry.title)
        return True

    if entry.daily_sent_at is not None:
        logger.info(
            "Daily APOD for %s was already sent at %s; skipping.",
            entry.apod_date,
            entry.daily_sent_at,
        )
        return False

    bot_token, chat_id = require_telegram_settings(settings)
    record_apod_request(settings.database_url, entry.apod_date, entry.title, source="daily")
    message_id = send_apod_sync(bot_token, chat_id, entry)
    mark_daily_sent(settings.database_url, entry.apod_date, message_id)
    logger.info(
        "Sent daily APOD for %s (message_id=%s): %s",
        entry.apod_date,
        message_id,
        entry.title,
    )
    return True


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Fetch and deliver NASA APOD entries.")
    parser.add_argument(
        "--date",
        dest="raw_date",
        default=None,
        help="Optional APOD date in YYMMDD (260101) or YYYY-MM-DD (2026-01-01) format.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the daily Misty pipeline from CLI."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    args = _build_parser().parse_args(argv)

    try:
        target_date = parse_apod_date(args.raw_date) if args.raw_date is not None else None
        settings = load_settings()
        run_daily_apod(settings, target_date=target_date)
    except (ValueError, ApodError, TelegramError) as exc:
        logger.error("Pipeline failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
