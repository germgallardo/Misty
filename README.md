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

**Phase 0 complete.** The infrastructure layer is in place:

- PostgreSQL 16 runs in Docker Compose with a persistent volume.
- `src/misty/config.py` loads configuration from `.env`.
- `src/misty/storage.py` connects to PostgreSQL, applies the schema, and verifies the setup.
- `sql/schema.sql` defines the `articles` table (the foundation for the future news pipeline).
- Tests pass against both the configuration layer and the database schema.

The pipeline modules (APOD fetcher, Telegram bot, news collector) are not yet implemented.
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
```

### 6. Run the tests

```powershell
pytest
```

Expected result with PostgreSQL running: **4 passed**.
If PostgreSQL is stopped, the live connection test is skipped: **3 passed, 1 skipped**.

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