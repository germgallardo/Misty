"""Client for the NASA Science APOD API (WordPress apod-basic endpoint)."""

from datetime import date, datetime

import httpx

from misty.models import ApodEntry

APOD_API_URL = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"


class ApodError(Exception):
    """Raised when fetching or parsing an APOD entry fails."""


def parse_apod_date(raw_date: str) -> date:
    """Parse an APOD date string in YYMMDD or YYYY-MM-DD format into a date.

    Raises:
        ValueError: If raw_date does not match YYMMDD or YYYY-MM-DD, or is not a valid date.
    """
    cleaned = raw_date.strip()
    for fmt in ("%y%m%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"Invalid APOD date {raw_date!r}. Expected YYMMDD (e.g. 260101) or YYYY-MM-DD (e.g. 2026-01-01)."
    )


def _clean_optional_str(value: object) -> str | None:
    """Return stripped string if non-empty, otherwise None."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _parse_apod_item(item: object) -> ApodEntry:
    """Validate and convert a single APOD JSON object into an ApodEntry."""
    if not isinstance(item, dict):
        raise ApodError("Unexpected APOD item format: expected a JSON object.")

    raw_date = item.get("date")
    raw_title = item.get("title")
    if not isinstance(raw_date, str) or not isinstance(raw_title, str) or not raw_title.strip():
        raise ApodError("APOD response is missing required 'date' or 'title' fields.")

    try:
        apod_date = date.fromisoformat(raw_date)
    except ValueError as exc:
        raise ApodError(f"Invalid APOD date format: {raw_date!r}") from exc

    return ApodEntry(
        apod_date=apod_date,
        title=raw_title.strip(),
        explanation=_clean_optional_str(item.get("explanation")),
        media_type=_clean_optional_str(item.get("media_type")),
        permalink=_clean_optional_str(item.get("permalink")),
        hdurl=_clean_optional_str(item.get("hdurl")),
        copyright=_clean_optional_str(item.get("copyright")),
        alt_text=_clean_optional_str(item.get("alt")),
    )


def _extract_entry_payload(payload: object, target_date: date | None) -> dict:
    """Extract the target APOD object from either a list or single-object response."""
    if isinstance(payload, dict):
        selected = payload
    elif isinstance(payload, list):
        if not payload:
            raise ApodError("NASA APOD API returned an empty list.")
        selected = payload[0]
    else:
        raise ApodError("Unexpected APOD response format: expected a JSON list or object.")

    if not isinstance(selected, dict):
        raise ApodError("Unexpected APOD item format: expected a JSON object.")

    if target_date is not None and selected.get("date") != target_date.isoformat():
        raise ApodError(f"No APOD entry found for {target_date.isoformat()}.")

    return selected


def fetch_apod(
    target_date: date | None = None,
    client: httpx.Client | None = None,
) -> ApodEntry:
    """Fetch an APOD entry from NASA Science's apod-basic endpoint.

    When target_date is None, fetches the general endpoint and returns the latest entry.
    When target_date is provided, fetches /apod-basic/<YYMMDD> directly.

    Raises:
        ApodError: On network failures, HTTP errors, missing dates, or invalid JSON.
    """
    url = (
        f"{APOD_API_URL}/{target_date.strftime('%y%m%d')}"
        if target_date is not None
        else APOD_API_URL
    )

    try:
        if client is not None:
            response = client.get(url, timeout=15.0)
        else:
            with httpx.Client(timeout=15.0) as owned_client:
                response = owned_client.get(url)
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        raise ApodError(f"NASA APOD API returned HTTP {status}.") from exc
    except httpx.RequestError as exc:
        raise ApodError(f"Network error while calling NASA APOD API: {exc}") from exc
    except ValueError as exc:
        raise ApodError("NASA APOD API returned invalid JSON.") from exc

    item = _extract_entry_payload(payload, target_date)
    return _parse_apod_item(item)
