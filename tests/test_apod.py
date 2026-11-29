"""Unit tests for the NASA Science APOD API client (apod-basic)."""

from datetime import date

import httpx
import pytest

from misty.apod import APOD_API_URL, ApodError, fetch_apod


def _make_client(
    status_code: int,
    payload: object,
    captured_urls: list[str] | None = None,
) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if captured_urls is not None:
            captured_urls.append(str(request.url))
        return httpx.Response(status_code=status_code, json=payload)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_apod_parses_latest_image_entry() -> None:
    captured_urls: list[str] = []
    client = _make_client(
        200,
        [
            {
                "date": "2026-11-29",
                "post_id": 1523750,
                "title": "Barnard 68: Dark Molecular Cloud",
                "permalink": "https://science.nasa.gov/image-article/apod-2026-november-29/",
                "media_type": "image",
                "explanation": "A dark absorption nebula in Ophiuchus.",
                "copyright": "FORS Team, ESO",
                "alt": "A dark comma-shaped cloud in a dense star field.",
                "url": "https://assets.science.nasa.gov/dynamicimage/barnard68_med.jpg",
                "hdurl": "https://assets.science.nasa.gov/dynamicimage/barnard68_4000.jpg",
            },
            {
                "date": "2026-11-28",
                "title": "Older Entry",
            },
        ],
        captured_urls=captured_urls,
    )

    entry = fetch_apod(client=client)

    assert captured_urls == [APOD_API_URL]
    assert entry.apod_date == date(2026, 11, 29)
    assert entry.title == "Barnard 68: Dark Molecular Cloud"
    assert entry.explanation == "A dark absorption nebula in Ophiuchus."
    assert entry.media_type == "image"
    assert entry.permalink == "https://science.nasa.gov/image-article/apod-2026-november-29/"
    assert entry.url == "https://assets.science.nasa.gov/dynamicimage/barnard68_med.jpg"
    assert entry.hdurl == "https://assets.science.nasa.gov/dynamicimage/barnard68_4000.jpg"
    assert entry.copyright == "FORS Team, ESO"
    assert entry.alt_text == "A dark comma-shaped cloud in a dense star field."


def test_fetch_apod_selects_specific_target_date_and_handles_video() -> None:
    client = _make_client(
        200,
        [
            {
                "date": "2026-11-29",
                "title": "Newer Image",
                "media_type": "image",
            },
            {
                "date": "2026-11-28",
                "title": "Solar Flare Time-Lapse",
                "explanation": "Video of a solar eruption.",
                "media_type": "video",
                "permalink": "https://science.nasa.gov/image-article/apod-2026-november-28/",
                "url": "https://www.youtube.com/embed/example",
                "hdurl": None,
                "copyright": "",
                "alt": None,
            },
        ],
    )

    entry = fetch_apod(target_date=date(2026, 11, 28), client=client)

    assert entry.apod_date == date(2026, 11, 28)
    assert entry.title == "Solar Flare Time-Lapse"
    assert entry.media_type == "video"
    assert entry.permalink == "https://science.nasa.gov/image-article/apod-2026-november-28/"
    assert entry.url == "https://www.youtube.com/embed/example"
    assert entry.hdurl is None
    assert entry.copyright is None
    assert entry.alt_text is None


def test_fetch_apod_raises_when_target_date_not_found() -> None:
    client = _make_client(200, [{"date": "2026-11-29", "title": "Today"}])

    with pytest.raises(ApodError, match="2026-11-01"):
        fetch_apod(target_date=date(2026, 11, 1), client=client)


def test_fetch_apod_raises_on_empty_list() -> None:
    client = _make_client(200, [])

    with pytest.raises(ApodError, match="empty list"):
        fetch_apod(client=client)


@pytest.mark.parametrize("status_code", [404, 429, 500])
def test_fetch_apod_raises_on_http_error(status_code: int) -> None:
    client = _make_client(status_code, {"message": "error"})

    with pytest.raises(ApodError, match=f"HTTP {status_code}"):
        fetch_apod(client=client)


def test_fetch_apod_raises_on_missing_required_fields() -> None:
    client = _make_client(200, [{"explanation": "No date or title"}])

    with pytest.raises(ApodError, match="missing required"):
        fetch_apod(client=client)


def test_fetch_apod_raises_on_invalid_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not-json")

    client = httpx.Client(transport=httpx.MockTransport(handler))

    with pytest.raises(ApodError, match="invalid JSON"):
        fetch_apod(client=client)
