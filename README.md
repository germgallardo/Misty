# Misty

Misty is a personal astronomy and cosmology assistant written in Python.

It starts simple: every day it fetches the **NASA Astronomy Picture of the Day (APOD)**,
stores it in PostgreSQL, and delivers it to a Telegram chat with its title and explanation in
the original language. You can rate each image (👍 / 👎 / ⭐) directly in Telegram, and Misty
keeps a history of your favourites.

In later phases, Misty will expand to collect daily scientific news from RSS feeds (NASA, ESA,
arXiv, and others), evaluate relevance with the Gemini API, and generate short Spanish summaries —
personalised over time using your feedback history.

---

## Current Status

**Phase 2 complete.** The APOD collection, persistence, and Telegram delivery system is working:

- PostgreSQL 16 runs in Docker Compose with a persistent volume.
- `src/misty/config.py` loads `DATABASE_URL`, `NASA_API_KEY`, `TELEGRAM_BOT_TOKEN`, and `TELEGRAM_CHAT_ID` from `.env`.
- `src/misty/models.py` defines the `ApodEntry` dataclass.
- `src/misty/apod.py` fetches APOD entries from `https://science.nasa.gov/wp-json/wp/v2/apod-basic` using `httpx`.
- `src/misty/storage.py` manages PostgreSQL connections, schema migrations, cached lookups, transactional request history (`apod_requests`), and delivery tracking (`daily_sent_at`, `last_sent_at`).
- `src/misty/notifier.py` sends APOD images/videos and explanations to Telegram via `python-telegram-bot`.
- `src/misty/bot.py` runs an authorized long-polling Telegram bot (`/start`, `/apod`, `/apod YYMMDD`, `/apod YYYY-MM-DD`).
- `src/misty/main.py` orchestrates daily automatic Telegram delivery (`python -m misty.main`) and manual CLI fetches (`python -m misty.main --date ...`).
- `sql/schema.sql` defines `articles` (Phase 4 foundation), `apod_entries`, and `apod_requests`.

Interactive ratings (Phase 3) and the RSS news pipeline (Phase 4) are not yet implemented.
See [`docs/roadmap.md`](docs/roadmap.md) for the full plan.

---

## Documentation

| Document | Contents |
| :--- | :--- |
| [`docs/architecture.md`](docs/architecture.md) | Architecture overview, information flow diagram, component responsibilities, file structure, database schema |
| [`docs/roadmap.md`](docs/roadmap.md) | Development phases with tasks and verification criteria |
| [`docs/decisions.md`](docs/decisions.md) | Confirmed technical decisions and their rationale |

---

## Setup

### Prerequisites

- Python 3.12 or later
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (for the PostgreSQL container)

### 1. Clone and enter the project

```powershell
cd Misty
```

### 2. Create the environment file

```powershell
Copy-Item .env.example .env
```

Open `.env` and fill in any values you want to override. The defaults work for local development.

### 3. Start PostgreSQL

```powershell
docker compose up -d
```

This starts the `misty_postgres` container on `localhost:5432`.
Data is stored in the `postgres_data` Docker volume and survives container restarts.

To stop PostgreSQL without deleting data:

```powershell
docker compose stop
```

To stop and remove the container (data volume is preserved):

```powershell
docker compose down
```

### 4. Create the Python virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
```

### 5. Apply the database schema and verify the connection

```powershell
python -m misty.storage
```

Expected output:

```
PostgreSQL connection OK: True
Table 'articles' exists: True
Table 'apod_entries' exists: True
Table 'apod_requests' exists: True
```

### 6. Run the daily APOD pipeline or Telegram bot

```powershell
# Daily automatic delivery to Telegram (skips if daily_sent_at is already set)
python -m misty.main

# Manual CLI fetch/cache for a specific date (does not send to Telegram)
python -m misty.main --date 260101
python -m misty.main --date 2026-01-01

# Start the interactive Telegram bot (long polling)
python -m misty.bot
```

### 7. Run the tests

```powershell
pytest
```

If PostgreSQL is stopped, the live database tests are skipped automatically.

---

## Logs

Misty writes logs to both the console and `logs/misty.log` (ignored by Git) using rotating log
files (2 MB max per file, up to 3 backup files: `misty.log.1`, `misty.log.2`, `misty.log.3`).

To inspect recent logs in PowerShell:

```powershell
Get-Content logs\misty.log -Tail 50
```

To follow logs live while running the bot:

```powershell
Get-Content logs\misty.log -Tail 50 -Wait
```

---

## Project Structure

```text
Misty/
├── .env                  # Local secrets — never committed to Git
├── .env.example          # Template with all required variable names
├── docker-compose.yml    # PostgreSQL 16 service and persistent volume
├── pyproject.toml        # Package metadata and pytest configuration
├── requirements.txt      # Python dependencies
├── docs/                 # Technical documentation
├── sql/
│   └── schema.sql        # PostgreSQL table definitions
├── src/
│   └── misty/            # Python package
│       ├── config.py     # Settings loading from .env
│       └── storage.py    # Database connection and schema helpers
└── tests/                # Automated tests
```

See [`docs/architecture.md`](docs/architecture.md) for the full file structure including planned modules.

---

## Development Guidelines

See [`AGENTS.md`](AGENTS.md) for the coding conventions, documentation policy, and contribution rules for this project.