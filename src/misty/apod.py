"""Client for the NASA Science APOD API (WordPress apod-basic endpoint)."""

from datetime import date

import httpx

from misty.models import ApodEntry

APOD_API_URL = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"


class ApodError(Exception):
    """Raised when fetching or parsing an APOD entry fails."""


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
        url=_clean_optional_str(item.get("url")),
        hdurl=_clean_optional_str(item.get("hdurl")),
        copyright=_clean_optional_str(item.get("copyright")),
        alt_text=_clean_optional_str(item.get("alt")),
    )


def _select_entry_payload(payload: object, target_date: date | None) -> dict:
    """Select the matching APOD item from the API response payload."""
    if isinstance(payload, dict):
        selected = payload
    elif isinstance(payload, list):
        if not payload:
            raise ApodError("NASA APOD API returned an empty list.")
        if target_date is None:
            selected = payload[0]
        else:
            target_iso = target_date.isoformat()
            selected = next(
                (
                    item
                    for item in payload
                    if isinstance(item, dict) and item.get("date") == target_iso
                ),
                None,
            )
            if selected is None:
                raise ApodError(f"No APOD entry found for {target_iso}.")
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

    The endpoint returns a list of recent APOD entries ordered newest-first.
    When target_date is provided, the matching date is selected from the response.

    Raises:
        ApodError: On network failures, HTTP errors, missing dates, or invalid JSON.
    """
    try:
        if client is not None:
            response = client.get(APOD_API_URL, timeout=15.0)
        else:
            with httpx.Client(timeout=15.0) as owned_client:
                response = owned_client.get(APOD_API_URL)
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        raise ApodError(f"NASA APOD API returned HTTP {status}.") from exc
    except httpx.RequestError as exc:
        raise ApodError(f"Network error while calling NASA APOD API: {exc}") from exc
    except ValueError as exc:
        raise ApodError("NASA APOD API returned invalid JSON.") from exc

    item = _select_entry_payload(payload, target_date)
    return _parse_apod_item(item)
