"""Data models passed between Misty pipeline components."""

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class ApodEntry:
    """Represents one NASA Astronomy Picture of the Day entry."""

    apod_date: date
    title: str
    explanation: str | None = None
    media_type: str | None = None
    permalink: str | None = None
    hdurl: str | None = None
    copyright: str | None = None
    alt_text: str | None = None
    fetched_at: datetime | None = None
    request_count: int = 0
    last_requested_at: datetime | None = None
    last_sent_at: datetime | None = None
    daily_sent_at: datetime | None = None
    telegram_message_id: int | None = None
    rating: int | None = None
    is_favorite: bool = False
