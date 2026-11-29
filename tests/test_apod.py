"""Unit tests for the NASA APOD API client."""

from datetime import date
import json

import httpx
import pytest

from misty.apod import ApodError, fetch_apod


def _make_client(status_code: int, payload: object, captured_params: dict | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if captured_params is not None:
            captured_params.update(dict(request.url.params))
        return httpx.Response(status_code=status_code, json=payload)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_apod_parses_image_entry() -> None:
    captured: dict[str, str] = {}
    client = _make_client(
        200,
        {
            "date": "2026-11-28",
            "title": "The Pillars of Creation",
            "explanation": "A star-forming region in the Eagle Nebula.",
            "media_type": "image",
            "url": "https://apod.nasa.gov/apod/image/pillars.jpg",
            "hdurl": "https://apod.nasa.gov/apod/image/pillars_hd.jpg",
            "copyright": "NASA / ESA",
        },
        captured_params=captured,
    )

    entry = fetch_apod(api_key="test-key", target_date=date(2026, 11, 28), client=client)

    assert captured == {"api_key": "test-key", "date": "2026-11-28"}
    assert entry.apod_date == date(2026, 11, 28)
    assert entry.title == "The Pillars of Creation"
    assert entry.explanation == "A star-forming region in the Eagle Nebula."
    assert entry.media_type == "image"
    assert entry.permalink == "https://apod.nasa.gov/apod/image/pillars.jpg"
    assert entry.hdurl == "https://apod.nasa.gov/apod/image/pillars_hd.jpg"
    assert entry.copyright == "NASA / ESA"


def test_fetch_apod_handles_video_without_hdurl_or_copyright() -> None:
    client = _make_client(
        200,
        {
            "date": "2026-11-27",
            "title": "Solar Flare Time-Lapse",
            "explanation": "Video of a solar eruption.",
            "media_type": "video",
            "url": "https://www.youtube.com/embed/example",
        },
    )

    entry = fetch_apod(api_key="test-key", client=client)

    assert entry.media_type == "video"
    assert entry.hdurl is None
    assert entry.copyright is None
    assert entry.permalink == "https://www.youtube.com/embed/example"


@pytest.mark.parametrize("status_code", [404, 429, 500])
def test_fetch_apod_raises_on_http_error(status_code: int) -> None:
    client = _make_client(status_code, {"msg": "error"})

    with pytest.raises(ApodError, match=f"HTTP {status_code}"):
        fetch_apod(api_key="test-key", client=client)


def test_fetch_apod_raises_on_missing_required_fields() -> None:
    client = _make_client(200, {"explanation": "No date or title"})

    with pytest.raises(ApodError, match="missing required"):
        fetch_apod(api_key="test-key", client=client)


def test_fetch_apod_raises_on_invalid_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not-json")

    client = httpx.Client(transport=httpx.MockTransport(handler))

    with pytest.raises(ApodError, match="invalid JSON"):
        fetch_apod(api_key="test-key", client=client)
