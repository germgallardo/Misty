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
    url TEXT,
    hdurl TEXT,
    copyright TEXT,
    alt_text TEXT,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sent_at TIMESTAMPTZ,
    telegram_message_id BIGINT,
    rating SMALLINT,
    is_favorite BOOLEAN NOT NULL DEFAULT FALSE
);

ALTER TABLE apod_entries
    ADD COLUMN IF NOT EXISTS url TEXT;
