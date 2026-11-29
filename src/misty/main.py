"""Daily pipeline entry point for Misty."""

import argparse
from datetime import date
import logging
from typing import Sequence

from misty.apod import ApodError, fetch_apod, parse_apod_date
from misty.config import Settings, load_settings
from misty.storage import init_schema, save_apod_entry

logger = logging.getLogger(__name__)


def run_daily_apod(settings: Settings, target_date: date | None = None) -> bool:
    """Fetch today's (or target_date's) APOD and store it if not already saved.

    Returns:
        True if a new entry was inserted, False if it was already stored.
    """
    init_schema(settings.database_url)
    entry = fetch_apod(target_date=target_date)
    inserted = save_apod_entry(settings.database_url, entry)

    if inserted:
        logger.info("Saved new APOD entry for %s: %s", entry.apod_date, entry.title)
    else:
        logger.info("APOD entry for %s already exists; skipped.", entry.apod_date)

    return inserted


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Fetch and store NASA APOD entries.")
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
    except (ValueError, ApodError) as exc:
        logger.error("Pipeline failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
