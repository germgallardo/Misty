# Architecture — Misty

This document describes the **current** state of Misty's architecture and the planned evolution
of the system. The project is in **Phase 1**: the infrastructure and APOD fetch-and-store
pipeline are complete; Telegram delivery, feedback, and the RSS news pipeline are planned.

Sections marked ⬜ are planned but not implemented.

---

## What Misty Is

Misty is a **daily batch pipeline**: a Python script that runs once a day to fetch the NASA
Astronomy Picture of the Day (APOD), store it in PostgreSQL, and deliver it to a Telegram chat.
You can rate each image directly in Telegram and consult your history of favourites.

In later phases, Misty will expand to collect scientific news from RSS feeds, evaluate relevance
with Gemini, and generate personalised Spanish summaries.

There is no web server, no always-running process (except the feedback bot listener in Phase 3),
and no message queue. Each component is a plain Python module. This keeps the system easy to run,
debug, and extend one piece at a time.

---

## Current State (Phase 1)

The infrastructure and APOD collection layers are implemented:

- **Docker Compose** runs PostgreSQL 16 in a container on `localhost:5432`.
- **`src/misty/config.py`** loads `DATABASE_URL` and `NASA_API_KEY` from `.env`.
- **`src/misty/models.py`** defines the `ApodEntry` dataclass.
- **`src/misty/apod.py`** fetches APOD entries from `https://science.nasa.gov/wp-json/wp/v2/apod-basic` (latest or `/<YYMMDD>` for a specific date) using `httpx`.
- **`src/misty/storage.py`** connects to PostgreSQL, applies `sql/schema.sql`, and inserts APOD entries with `ON CONFLICT (apod_date) DO NOTHING`.
- **`src/misty/main.py`** orchestrates the daily APOD fetch-and-store pipeline (with optional `--date`).
- **`sql/schema.sql`** defines `articles` (Phase 4 foundation) and `apod_entries` (Phase 1).

Telegram delivery, user feedback, and the RSS news pipeline are planned for Phases 2–4.

---

## Full Information Flow (Current + Planned)

The diagram covers the full intended system across all phases.
Solid arrows are **implemented** paths; dashed arrows and ⬜ nodes are **planned**.

```mermaid
flowchart TD
    subgraph Host["Your PC (Windows)"]
        ENV[".env\nAPI keys, DB URL, tokens"]
        CONFIG["src/misty/config.py ✅\nLoads .env into Settings"]
        STORAGE["src/misty/storage.py ✅\npsycopg SQL helpers"]
        APOD["src/misty/apod.py ✅\nFetches APOD from NASA Science API"]
        MAIN["src/misty/main.py ✅\nDaily pipeline orchestrator"]
        NOTIFIER["src/misty/notifier.py ⬜\nSends image to Telegram"]
        FEEDBACK["src/misty/feedback_bot.py ⬜\nListens to ratings"]
        COLLECTOR["src/misty/collector.py ⬜\nFetches RSS news (Phase 4)"]
        EVALUATOR["src/misty/evaluator.py ⬜\nGemini scoring (Phase 4)"]
    end

    subgraph DockerCompose["Docker Compose"]
        PG[("PostgreSQL 16\nmisty_postgres\nport 5432\nvolume: postgres_data")]
    end

    subgraph NASA["NASA (External)"]
        APOD_API["APOD API ✅\nscience.nasa.gov/wp-json/wp/v2/apod-basic"]
    end

    subgraph TelegramSvc["Telegram (External)"]
        TGAPI["Bot API ⬜\npython-telegram-bot"]
        USER["You ⬜\nTelegram app"]
    end

    subgraph NewsFeeds["News Feeds — Phase 4 (External)"]
        RSS["RSS / Atom ⬜\nNASA, ESA, arXiv"]
        GEMINI["Gemini API ⬜\ngoogle-genai"]
    end

    ENV --> CONFIG
    CONFIG --> MAIN
    MAIN --> APOD
    APOD_API -->|"HTTPS GET ✅"| APOD
    APOD -->|"ApodEntry ✅"| MAIN
    MAIN --> STORAGE
    STORAGE <-->|"SQL ✅"| PG

    MAIN -.-> NOTIFIER
    NOTIFIER <-.->|"HTTPS"| TGAPI
    TGAPI -.-> USER

    USER -.->|"rating buttons"| TGAPI
    TGAPI -.-> FEEDBACK
    FEEDBACK -.->|"SQL"| PG

    MAIN -.-> COLLECTOR
    RSS -.->|"HTTP GET"| COLLECTOR
    COLLECTOR -.->|"list[Article]"| MAIN
    MAIN -.-> EVALUATOR
    EVALUATOR <-.->|"HTTPS / JSON"| GEMINI
    EVALUATOR -.->|"score + summary"| MAIN
```

**Legend:** ✅ Implemented — ⬜ Planned — solid arrow: working data path — dashed arrow: planned path

---

## Component Responsibilities

### ✅ Implemented

| File | Responsibility |
| :--- | :--- |
| `docker-compose.yml` | Declares the `postgres:16-alpine` service (`misty_postgres`), exposes port 5432, mounts the named volume `postgres_data` so data survives restarts, and runs a `pg_isready` healthcheck every 5 s. |
| `.env` / `.env.example` | Stores secrets and runtime configuration outside source code. `python-dotenv` loads this file at startup. `.env` is never committed to Git. |
| `src/misty/config.py` | Reads `DATABASE_URL` from the environment via `python-dotenv`. Returns a frozen `Settings` dataclass; raises `ValueError` immediately if a required variable is missing or empty. |
| `src/misty/storage.py` | Opens PostgreSQL connections with `psycopg` v3. Provides: `get_connection`, `check_connection` (runs `SELECT 1`), `init_schema` (executes `sql/schema.sql` idempotently), `table_exists`. Running `python -m misty.storage` applies the schema and prints a status report. |
| `sql/schema.sql` | Defines the `articles` table (news pipeline foundation, Phase 4). All `CREATE` statements use `IF NOT EXISTS`, making the script safe to run multiple times. The `apod_entries` table will be added here in Phase 1. |
| `src/misty/__init__.py` | Package marker. |
| `tests/test_config.py` | Unit tests for configuration loading; requires no network or database. |
| `tests/test_storage.py` | Tests the SQL schema structure by reading the file directly (offline); also contains a live connection test that skips gracefully if PostgreSQL is unreachable. |

### ⬜ Planned

| File | Phase | Responsibility |
| :--- | :---: | :--- |
| `src/misty/models.py` | 1 | `@dataclass` definitions for `ApodEntry` and (Phase 4) `Article`, `EvaluatedArticle`. |
| `src/misty/apod.py` | 1 | Calls the NASA APOD API, deserialises the response into an `ApodEntry`, and handles errors (rate limits, missing HD URL, video days). |
| `src/misty/main.py` | 1 | Daily pipeline orchestrator: load settings → fetch APOD → store if new → (Phase 2) notify → log summary. |
| `src/misty/notifier.py` | 2 | Formats and sends the daily APOD image (or video link) via `python-telegram-bot`. Records `sent_at` and `telegram_message_id`. Skips sending if already sent today. |
| `src/misty/feedback_bot.py` | 3 | Polling bot that listens for inline button callbacks (👍 / 👎 / neutral / ⭐ favourite) and writes ratings to `apod_entries`. |
| `src/misty/collector.py` | 4 | Downloads RSS/Atom feeds with `feedparser`, normalises entries into `Article` objects, and stores new ones (deduplication by URL). |
| `src/misty/evaluator.py` | 4 | Calls the Gemini API (`google-genai`) with a structured JSON output schema to score news articles and generate Spanish summaries. |

---

## Project File Structure

```text
Misty/
├── .env                        # Local secrets — never committed (in .gitignore)
├── .env.example                # Template with all required variable names
├── .gitignore
├── AGENTS.md                   # Development guidelines for this project
├── README.md                   # Project description and setup instructions
├── docker-compose.yml          # PostgreSQL 16 service + persistent volume
├── pyproject.toml              # Package metadata, build config, pytest settings
├── requirements.txt            # Pinned dependencies (pip install -r)
├── docs/
│   ├── architecture.md         # This file
│   ├── decisions.md            # Confirmed technical decisions and rationale
│   └── roadmap.md              # Phases, tasks, and verification criteria
├── sql/
│   └── schema.sql              # PostgreSQL table definitions (idempotent)
└── src/
    └── misty/
        ├── __init__.py         # Package marker
        ├── config.py    ✅     # Settings dataclass + .env loading
        ├── storage.py   ✅     # psycopg connection and schema helpers
        ├── models.py    ⬜     # ApodEntry, Article dataclasses (Phase 1)
        ├── apod.py      ⬜     # NASA APOD API client (Phase 1)
        ├── main.py      ⬜     # Daily pipeline orchestrator (Phase 1)
        ├── notifier.py  ⬜     # Telegram delivery (Phase 2)
        ├── feedback_bot.py ⬜  # Inline button listener (Phase 3)
        ├── collector.py ⬜     # RSS news fetcher (Phase 4)
        └── evaluator.py ⬜     # Gemini evaluator (Phase 4)
└── tests/
    ├── test_config.py   ✅     # Config loading unit tests
    └── test_storage.py  ✅     # Schema and connection tests
```

---

## Database Schema

### `articles` — Phase 0 ✅ (already in `sql/schema.sql`)

The `articles` table was created in Phase 0 as the structural foundation for the news pipeline.
It is already applied to the running PostgreSQL database.

```sql
CREATE TABLE IF NOT EXISTS articles (
    id              BIGSERIAL    PRIMARY KEY,
    title           TEXT         NOT NULL,
    url             TEXT         NOT NULL UNIQUE,     -- deduplication key
    source          TEXT         NOT NULL,            -- e.g. 'NASA', 'arXiv'
    status          TEXT         NOT NULL DEFAULT 'collected'
                                 CHECK (status IN ('collected', 'evaluated', 'selected', 'sent')),
    published_at    TIMESTAMPTZ,                      -- from the RSS feed
    collected_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    summary         TEXT,                             -- Spanish summary (Phase 4, Gemini)
    relevance_score SMALLINT     CHECK (relevance_score BETWEEN 1 AND 10),
    sent_at         TIMESTAMPTZ                       -- set when Telegram confirms delivery
);

CREATE INDEX IF NOT EXISTS idx_articles_status ON articles (status);
```

> [!NOTE]
> `UNIQUE` on `url` means the database itself rejects duplicate articles at insert time.
> The application uses `INSERT ... ON CONFLICT (url) DO NOTHING` to skip duplicates silently.

> [!NOTE]
> `TIMESTAMPTZ` stores dates as UTC internally and converts to any timezone on output.
> This prevents subtle bugs when the local clock, the Docker container, and the RSS feed's
> timezone all differ.

### `apod_entries` — Phase 1 ✅ (in `sql/schema.sql`)

`apod_date DATE PRIMARY KEY` is the natural deduplication key — there is exactly one APOD per
calendar day. `sent_at` and `telegram_message_id` let the bot avoid re-sending an image and
allow future interactions.

```sql
CREATE TABLE IF NOT EXISTS apod_entries (
    apod_date           DATE         PRIMARY KEY,
    title               TEXT         NOT NULL,
    explanation         TEXT,
    media_type          TEXT,                       -- 'image', 'video', etc.
    permalink           TEXT,                       -- APOD web page URL
    hdurl               TEXT,                       -- HD image URL (may be NULL)
    copyright           TEXT,                       -- attribution / rights holder
    alt_text            TEXT,                       -- accessibility description (from 'alt')
    fetched_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    request_count       INTEGER      NOT NULL DEFAULT 0,
    last_requested_at   TIMESTAMPTZ,
    last_sent_at        TIMESTAMPTZ,                -- last manual or daily Telegram send
    daily_sent_at       TIMESTAMPTZ,                -- daily automatic Telegram send
    telegram_message_id BIGINT,                     -- Telegram message ID for daily delivery
    rating              SMALLINT,                   -- 👍=1, neutral=0, 👎=-1
    is_favorite         BOOLEAN      NOT NULL DEFAULT FALSE
);
```

### `apod_requests` — Phase 2 ✅ (in `sql/schema.sql`)

```sql
CREATE TABLE IF NOT EXISTS apod_requests (
    id           BIGSERIAL    PRIMARY KEY,
    apod_date    DATE         NOT NULL REFERENCES apod_entries(apod_date) ON DELETE CASCADE,
    title        TEXT         NOT NULL,
    requested_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    source       TEXT         NOT NULL CHECK (source IN ('telegram', 'cli', 'daily'))
);
```

---

## Key Design Decisions

See [`docs/decisions.md`](decisions.md) for the full list with rationale.
