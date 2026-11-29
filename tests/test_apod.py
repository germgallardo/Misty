"""Unit tests for the NASA Science APOD API client and date parsing."""

from datetime import date

import httpx
import pytest

from misty.apod import APOD_API_URL, ApodError, fetch_apod, parse_apod_date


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


@pytest.mark.parametrize(
    ("raw_date", "expected"),
    [
        ("260101", date(2026, 1, 1)),
        ("2026-01-01", date(2026, 1, 1)),
        ("  261129  ", date(2026, 11, 29)),
        (" 2026-11-29 ", date(2026, 11, 29)),
    ],
)
def test_parse_apod_date_accepts_both_formats(raw_date: str, expected: date) -> None:
    assert parse_apod_date(raw_date) == expected


@pytest.mark.parametrize(
    "raw_date",
    [
        "",
        "20260101",
        "26-01-01",
        "260230",
        "2026-13-01",
        "not-a-date",
    ],
)
def test_parse_apod_date_rejects_invalid_inputs(raw_date: str) -> None:
    with pytest.raises(ValueError, match="Invalid APOD date"):
        parse_apod_date(raw_date)


def test_fetch_apod_latest_uses_general_endpoint() -> None:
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
    assert entry.hdurl == "https://assets.science.nasa.gov/dynamicimage/barnard68_4000.jpg"
    assert entry.copyright == "FORS Team, ESO"
    assert entry.alt_text == "A dark comma-shaped cloud in a dense star field."


def test_fetch_apod_specific_date_uses_yymmdd_endpoint_and_handles_video() -> None:
    captured_urls: list[str] = []
    client = _make_client(
        200,
        {
            "date": "2026-01-01",
            "title": "Solar Flare Time-Lapse",
            "explanation": "Video of a solar eruption.",
            "media_type": "video",
            "permalink": "https://science.nasa.gov/image-article/apod-2026-january-1/",
            "hdurl": None,
            "copyright": "",
            "alt": None,
        },
        captured_urls=captured_urls,
    )

    entry = fetch_apod(target_date=date(2026, 1, 1), client=client)

    assert captured_urls == [f"{APOD_API_URL}/260101"]
    assert entry.apod_date == date(2026, 1, 1)
    assert entry.title == "Solar Flare Time-Lapse"
    assert entry.media_type == "video"
    assert entry.permalink == "https://science.nasa.gov/image-article/apod-2026-january-1/"
    assert entry.hdurl is None
    assert entry.copyright is None
    assert entry.alt_text is None


def test_fetch_apod_raises_on_mismatched_target_date() -> None:
    client = _make_client(200, {"date": "2026-11-29", "title": "Wrong Date"})

    with pytest.raises(ApodError, match="2026-01-01"):
        fetch_apod(target_date=date(2026, 1, 1), client=client)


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
