"""Client for the NASA Astronomy Picture of the Day (APOD) API."""

from datetime import date

import httpx

from misty.models import ApodEntry

APOD_API_URL = "https://api.nasa.gov/planetary/apod"


class ApodError(Exception):
    """Raised when fetching or parsing an APOD entry fails."""


def _parse_apod_payload(payload: object) -> ApodEntry:
    """Validate and convert a raw JSON payload into an ApodEntry."""
    if not isinstance(payload, dict):
        raise ApodError("Unexpected APOD response format: expected a JSON object.")

    raw_date = payload.get("date")
    raw_title = payload.get("title")
    if not isinstance(raw_date, str) or not isinstance(raw_title, str) or not raw_title.strip():
        raise ApodError("APOD response is missing required 'date' or 'title' fields.")

    try:
        apod_date = date.fromisoformat(raw_date)
    except ValueError as exc:
        raise ApodError(f"Invalid APOD date format: {raw_date!r}") from exc

    return ApodEntry(
        apod_date=apod_date,
        title=raw_title.strip(),
        explanation=_clean_optional_str(payload.get("explanation")),
        media_type=_clean_optional_str(payload.get("media_type")),
        permalink=_clean_optional_str(payload.get("url")),
        hdurl=_clean_optional_str(payload.get("hdurl")),
        copyright=_clean_optional_str(payload.get("copyright")),
    )


def _clean_optional_str(value: object) -> str | None:
    """Return stripped string if non-empty, otherwise None."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped if stripped else None


def fetch_apod(
    api_key: str,
    target_date: date | None = None,
    client: httpx.Client | None = None,
) -> ApodEntry:
    """Fetch an APOD entry from NASA's API for today or a specific date.

    Raises:
        ApodError: On network failures, HTTP errors (e.g. 404/429), or invalid JSON.
    """
    params: dict[str, str] = {"api_key": api_key}
    if target_date is not None:
        params["date"] = target_date.isoformat()

    try:
        if client is not None:
            response = client.get(APOD_API_URL, params=params, timeout=15.0)
        else:
            with httpx.Client(timeout=15.0) as owned_client:
                response = owned_client.get(APOD_API_URL, params=params)
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        raise ApodError(f"NASA APOD API returned HTTP {status}.") from exc
    except httpx.RequestError as exc:
        raise ApodError(f"Network error while calling NASA APOD API: {exc}") from exc
    except ValueError as exc:
        raise ApodError("NASA APOD API returned invalid JSON.") from exc

    return _parse_apod_payload(payload)
