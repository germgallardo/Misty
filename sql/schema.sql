CREATE TABLE IF NOT EXISTS articles (
    id BIGSERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'collected'
        CHECK (status IN ('collected', 'evaluated', 'selected', 'sent')),
    published_at TIMESTAMPTZ,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    summary TEXT,
    relevance_score SMALLINT
        CHECK (relevance_score BETWEEN 1 AND 10),
    sent_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_articles_status ON articles (status);

CREATE TABLE IF NOT EXISTS apod_entries (
    apod_date DATE PRIMARY KEY,
    title TEXT NOT NULL,
    explanation TEXT,
    media_type TEXT,
    permalink TEXT,
    hdurl TEXT,
    copyright TEXT,
    alt_text TEXT,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    request_count INTEGER NOT NULL DEFAULT 0,
    last_requested_at TIMESTAMPTZ,
    last_sent_at TIMESTAMPTZ,
    daily_sent_at TIMESTAMPTZ,
    telegram_message_id BIGINT,
    rating SMALLINT,
    is_favorite BOOLEAN NOT NULL DEFAULT FALSE
);

ALTER TABLE apod_entries
    ADD COLUMN IF NOT EXISTS request_count INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS last_requested_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS last_sent_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS daily_sent_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS apod_requests (
    id BIGSERIAL PRIMARY KEY,
    apod_date DATE NOT NULL REFERENCES apod_entries(apod_date) ON DELETE CASCADE,
    title TEXT NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    source TEXT NOT NULL
        CHECK (source IN ('telegram', 'cli', 'daily'))
);

CREATE INDEX IF NOT EXISTS idx_apod_requests_apod_date ON apod_requests (apod_date);
