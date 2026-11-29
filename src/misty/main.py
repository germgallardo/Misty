"""Daily pipeline entry point for Misty."""

from datetime import date
import logging

from misty.apod import ApodError, fetch_apod
from misty.config import Settings, load_settings
from misty.storage import init_schema, save_apod_entry

logger = logging.getLogger(__name__)


def run_daily_apod(settings: Settings, target_date: date | None = None) -> bool:
    """Fetch today's (or target_date's) APOD and store it if not already saved.

    Returns:
        True if a new entry was inserted, False if it was already stored.
    """
    init_schema(settings.database_url)
    entry = fetch_apod(settings.nasa_api_key, target_date=target_date)
    inserted = save_apod_entry(settings.database_url, entry)

    if inserted:
        logger.info("Saved new APOD entry for %s: %s", entry.apod_date, entry.title)
    else:
        logger.info("APOD entry for %s already exists; skipped.", entry.apod_date)

    return inserted


def main() -> int:
    """Run the daily Misty pipeline from CLI."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    try:
        settings = load_settings()
        run_daily_apod(settings)
    except (ValueError, ApodError) as exc:
        logger.error("Pipeline failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
