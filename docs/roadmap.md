# Roadmap — Misty

This document tracks what has been built and what comes next.
Only decisions and features that have been explicitly discussed and agreed upon appear here.
The verification criteria for each phase are recorded alongside the tasks.

---

## Status Key

| Symbol | Meaning |
| :---: | :--- |
| ✅ | Done and verified |
| ⬜ | Planned, not started |

---

## Phase 0 — Environment, Docker and Database ✅

**Goal:** Working Python environment, PostgreSQL running in Docker, and a verified connection from Python.

### Tasks

- ✅ `docker-compose.yml` — PostgreSQL 16 (Alpine image), named volume `postgres_data`, `pg_isready` healthcheck
- ✅ `.env.example` — template with all future variable placeholders (`DATABASE_URL`, `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`)
- ✅ `pyproject.toml` and `requirements.txt` — initial dependencies: `psycopg[binary]`, `python-dotenv`, `pytest`
- ✅ Python virtual environment (`.venv`) set up with `pip install -r requirements.txt` and `pip install -e .`
- ✅ `sql/schema.sql` — `articles` table with all lifecycle columns, `status` CHECK constraint, `url` UNIQUE constraint, and `idx_articles_status` index
- ✅ `src/misty/__init__.py` — package marker
- ✅ `src/misty/config.py` — loads `DATABASE_URL` from `.env`; raises `ValueError` if missing
- ✅ `src/misty/storage.py` — `get_connection`, `check_connection`, `init_schema`, `table_exists`
- ✅ `tests/test_config.py` — unit tests for config loading (no network or DB required)
- ✅ `tests/test_storage.py` — schema structure test (offline) + live connection test (skips if DB is unreachable)
- ✅ `README.md` — project description and Phase 0 setup instructions
- ✅ `docs/architecture.md` — architecture overview, flow diagram, schema reference, file structure
- ✅ `docs/decisions.md` — confirmed technical decisions with rationale
- ✅ `docs/roadmap.md` — this file

### Verification

```powershell
docker compose up -d
python -m misty.storage   # PostgreSQL connection OK: True | Table 'articles' exists: True
pytest                     # 3 passed, 1 skipped (live test skips when DB is off)
```

---

## Phase 1 — APOD: Fetch and Store ✅

**Goal:** Call the NASA APOD API, obtain the daily image entry, and store it in PostgreSQL without duplicates.

### Tasks

- ✅ Add the `apod_entries` table to `sql/schema.sql` (alongside the existing `articles` table)
- ✅ Keep `NASA_API_KEY` in `.env.example` and `config.py` (default `DEMO_KEY`) for future NASA APIs
- ✅ `src/misty/models.py` — `@dataclass` for `ApodEntry` (all fields from `apod_entries`)
- ✅ `src/misty/apod.py` — HTTP client for `https://science.nasa.gov/wp-json/wp/v2/apod-basic`:
  - `fetch_apod()` fetches the latest entry when `target_date=None`, or `/apod-basic/<YYMMDD>` for a specific date
  - `parse_apod_date()` accepts both `YYMMDD` (`260101`) and `YYYY-MM-DD` (`2026-01-01`)
  - Maps `permalink`, `hdurl`, `alt` → `alt_text`, `copyright`, `media_type`, `explanation`, `title`, `date`
  - Handles errors: missing optional fields, video days (`media_type = 'video'`), HTTP errors, invalid JSON, mismatched date
- ✅ `src/misty/storage.py` — `save_apod_entry` using `INSERT ... ON CONFLICT (apod_date) DO NOTHING`
- ✅ `src/misty/main.py` — orchestrator with optional `--date` CLI argument (`YYMMDD` or `YYYY-MM-DD`)
- ✅ `tests/test_apod.py` and `tests/test_main.py` — unit tests using mocked responses (no real HTTP calls)
- ✅ `tests/test_storage.py` — schema validation + live insert/deduplication test
- ✅ Add `httpx` to `requirements.txt` and `pyproject.toml`

### Verification

Run `pytest` (all tests pass) and run `python -m misty.main` twice in a row: the first run inserts 1 row; the second skips the duplicate.

---

## Phase 2 — Telegram Bot and Daily Automation ✅

**Goal:** Integrate Telegram into Misty to send the daily APOD automatically and allow on-demand APOD queries through Telegram. Run everything locally, without requiring cloud hosting or a remote server.

### Tasks

- ✅ Create a Telegram bot via @BotFather and configure `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env` and `src/misty/config.py`.
- ✅ Add `python-telegram-bot` to project dependencies.
- ✅ Extend `sql/schema.sql`, `src/misty/models.py`, and `src/misty/storage.py` with `request_count`, `last_requested_at`, `last_sent_at`, `daily_sent_at`, and the transactional `apod_requests` history table.
- ✅ `src/misty/notifier.py` — format and send APOD entries:
  - Send images directly to Telegram.
  - Send videos directly when the URL points to a compatible, accessible video file.
  - Fall back to a video link when direct delivery is not possible.
  - Include the title, date, and full explanation, handling Telegram caption length limits.
- ✅ Integrate Telegram notifications into the existing daily pipeline (`src/misty/main.py`):
  - Check PostgreSQL cache before calling NASA (`get_or_fetch_apod`).
  - Skip delivery if `daily_sent_at` is already set.
  - Record `daily_sent_at`, `last_sent_at`, and `telegram_message_id` after confirmed delivery.
  - Allow retrying entries that are stored but have not been sent.
- ✅ `src/misty/bot.py` — implement the interactive Telegram bot:
  - Use long polling to receive incoming updates.
  - Restrict access strictly to `TELEGRAM_CHAT_ID`.
  - `/start` — welcome message and usage instructions.
  - `/apod` — send the latest APOD.
  - `/apod YYMMDD` — retrieve an APOD by date.
  - `/apod YYYY-MM-DD` — support the alternative date format.
  - Update `last_sent_at` on manual sends without modifying `daily_sent_at` or `telegram_message_id`.
  - Reuse the existing APOD fetching, date parsing and storage logic.
- ✅ Keep the interactive bot and daily pipeline as separate processes:
  - `python -m misty.bot` — keep the bot listening for Telegram commands.
  - `python -m misty.main` — execute the daily pipeline.
- ✅ Configure Windows Task Scheduler to run `python -m misty.main` daily at a chosen time.
- ✅ Document local setup, execution and troubleshooting in the `README`.

### Verification

- Start the bot locally and send `/start` through Telegram.
- Send `/apod` and verify that the latest APOD is returned.
- Send `/apod 260101` and `/apod 2026-01-01` and verify that the correct historical APOD is returned.
- Verify that images appear directly in Telegram and that videos are sent directly when supported, with a link fallback otherwise.
- Trigger the daily pipeline manually and confirm that the APOD is delivered.
- Confirm in PostgreSQL that `sent_at` and `telegram_message_id` are recorded after successful scheduled delivery.
- Run the daily pipeline again and confirm that the same APOD is not sent twice.
- Test failure scenarios and verify that unsuccessful deliveries are not marked as sent.

### Verification

Trigger the pipeline manually. Receive the image in Telegram with its title and explanation. Confirm in PostgreSQL that `sent_at` and `telegram_message_id` are set. Run again: confirm the image is not sent a second time.

---

## Phase 3 — Feedback and Interaction ⬜

**Goal:** Let the user rate each APOD in Telegram and keep a history of favourites.

### Tasks

- ⬜ Modify `src/misty/notifier.py` to attach inline buttons to each message: 👍 / neutral / 👎 / ⭐ favourite
- ⬜ `src/misty/feedback_bot.py` — polling bot that listens for button callbacks:
  - Writes `rating` (+1 / 0 / -1) and `is_favorite` to `apod_entries`
  - Acknowledges each button press with an answer to the callback query
- ⬜ Basic history command (`/history` or similar) that lists recent entries with their ratings
- ⬜ Extend `src/misty/storage.py` with query helpers: `get_favourites`, `get_history`

### Verification

Press each rating button on a Telegram message. Confirm the correct value is written to `apod_entries.rating`. Mark one entry as favourite and confirm `is_favorite = TRUE` in the database. Run the history query and confirm it returns recent entries.

---

## Phase 4 — News Collection and Evaluation ⬜

**Goal:** Extend Misty to collect daily scientific news from RSS feeds, deduplicate, evaluate relevance with Gemini, and generate short Spanish summaries.

### Tasks

- ⬜ Review the existing `articles` table schema:
  - Columns: `id`, `title`, `url` (UNIQUE), `source`, `status` (`'collected'` / `'evaluated'` / `'selected'` / `'sent'`), `published_at`, `collected_at`, `summary`, `relevance_score`, `sent_at`
- ⬜ `src/misty/models.py` — add `Article` and `EvaluatedArticle` dataclasses
- ⬜ `src/misty/sources.py` — list of RSS/Atom feed URLs (NASA Breaking News, ESA, arXiv `astro-ph`)
- ⬜ `src/misty/collector.py` — download feeds with `feedparser`, normalise into `Article`, store with `ON CONFLICT (url) DO NOTHING`
- ⬜ `src/misty/evaluator.py` — calls `google-genai` with a structured JSON output schema:
  - `relevance_score`: 1–10 (general scientific relevance; personalisation via feedback comes later)
  - `summary`: 2–3 sentences in Spanish
  - `reason`: brief explanation in English
- ⬜ `src/misty/storage.py` — add helpers: `save_articles`, `update_evaluation`, `mark_article_sent`
- ⬜ Extend `src/misty/notifier.py` to send 0–3 news articles per day alongside (or instead of) the APOD
- ⬜ `tests/test_collector.py` — unit tests for feed parsing (no network; uses sample data)
- ⬜ `tests/test_evaluator.py` — unit tests that mock the Gemini API response
- ⬜ Add `feedparser` and `google-genai` to `requirements.txt`

### Verification

Run the collector twice. The first run inserts N articles; the second inserts 0 duplicates. Run the evaluator on a small batch and confirm each article has a numeric score and a coherent Spanish summary in PostgreSQL. Receive a news digest in Telegram.

---

## Phase 5 — Personalisation and Future Extensions ⬜

**Goal:** Use feedback history to refine content selection, incorporate additional NASA APIs, and migrate to cloud scheduling when it makes sense.

### Tasks (not fully defined yet — to be detailed when Phase 4 is complete)

- ⬜ Inject APOD and article rating history into the Gemini prompt as few-shot context (personalised scoring)
- ⬜ Explore additional NASA APIs: DONKI (space weather), NeoWs (near-Earth objects), and others
- ⬜ Migrate daily execution from Windows Task Scheduler to GitHub Actions (requires a cloud-accessible PostgreSQL instance, e.g. Neon or Supabase free tier)

---

## Deferred / Not Yet Decided

- **Nature and Science as news sources** — their RSS feeds include titles and brief abstracts, but full articles are behind a paywall. The available metadata may still be enough for relevance scoring.
- **Additional news sources** beyond NASA, ESA, and arXiv.
- **Cloud PostgreSQL provider** (Neon, Supabase, or other) — decision deferred to Phase 5.
