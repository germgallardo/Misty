# Technical Decisions — Misty

This document records the confirmed technical decisions for the project.
It is a living document: add new entries when a significant decision is made and update
existing ones if the rationale changes.

---

## Language and Style

| Area | Decision | Why |
| :--- | :--- | :--- |
| **Source code** | English (identifiers, docstrings, comments) | Standard for open and collaborative projects; keeps terminology consistent with library docs. |
| **User-facing content** | Original language for APOD (titles and explanations come from NASA as-is); Spanish for Gemini-generated news summaries (Phase 4) | APOD content is authoritative in its original form. Generated news summaries target a Spanish-speaking reader. |
| **Documentation** | English (all files in `docs/`) | Consistent with the source code language. |

---

## Infrastructure

| Area | Decision | Why |
| :--- | :--- | :--- |
| **Database** | PostgreSQL 16 via Docker Compose | Isolated, reproducible, easy to start and stop with one command. No PostgreSQL installation needed on Windows. Data persists in a named Docker volume (`postgres_data`). |
| **Daily execution** | Windows Task Scheduler (Phases 1–4) → GitHub Actions (Phase 5) | Develop and debug locally first. Migrate to cloud-scheduled execution when the pipeline is stable and to learn CI/CD. |

---

## Python Stack

| Area | Decision | Why |
| :--- | :--- | :--- |
| **Package manager** | `pip` + `venv` | Included in Python; no extra tooling to learn at the start. |
| **Project layout** | `src/misty/` + `pyproject.toml` | Avoids import path conflicts; standard for modern Python packages; lets `pip install -e .` work correctly. |
| **Database driver** | `psycopg` v3 (`psycopg[binary]`) with raw SQL | Maximum transparency and real SQL learning. With only 2–3 tables, an ORM would add unnecessary abstraction. Key pattern: `INSERT ... ON CONFLICT DO NOTHING` for deduplication. |
| **Config loading** | `python-dotenv` + `@dataclass(frozen=True)` | Secrets stay out of source code. The frozen dataclass prevents accidental mutation of settings at runtime and provides clear type hints. |
| **HTTP client** | `httpx` (Phase 1) | Modern, clean API for making HTTP requests. Used to call the NASA APOD API. |
| **Telegram** | `python-telegram-bot` (Phase 2) | Chosen from Phase 0 to handle both simple message sending (Phase 2) and inline button callbacks for feedback (Phase 3) in the same library, avoiding a later migration. |
| **RSS parsing** | `feedparser` (Phase 4) | The standard Python library for heterogeneous RSS and Atom feeds. Simple and battle-tested. |
| **AI evaluation** | `google-genai` SDK (Phase 4) | Official Google SDK with native support for structured JSON output (Structured Outputs), which simplifies parsing Gemini's responses reliably. |

---

## Data and Pipeline Decisions

| Area | Decision | Why |
| :--- | :--- | :--- |
| **APOD as first source** | Start with NASA APOD before RSS news | APOD offers a single, clean, well-documented API endpoint with no deduplication complexity. It is the right place to learn API calls, storage, Telegram delivery, and user feedback before tackling the more complex news pipeline. |
| **APOD deduplication key** | `apod_date DATE PRIMARY KEY` | There is exactly one APOD per calendar day. The date is the natural key; no surrogate `id` is needed. |
| **Article deduplication key** | `UNIQUE` constraint on `articles.url` (Phase 4) | The database is the source of truth. No application-level set comparison needed; the DB rejects duplicates at insert time. |
| **Date fields** | `TIMESTAMPTZ` for timestamps, `DATE` for APOD dates | `TIMESTAMPTZ` stores as UTC and converts on output — avoids timezone bugs. `DATE` is used for `apod_date` because only the calendar date matters, not the time. |
| **APOD ratings** | Stored directly in `apod_entries` (`rating SMALLINT`, `is_favorite BOOLEAN`) | The rating is a property of the entry itself. No separate table needed at this scale. |
| **Article statuses** | `'collected'`, `'evaluated'`, `'selected'`, `'sent'` enforced by a `CHECK` constraint (Phase 4) | The DB prevents invalid states. Each stage of the pipeline is explicit and traceable. |
| **News sending threshold** | No hard minimum: 0 articles sent if none score above the threshold | Quality over quantity. Avoids sending filler content on slow news days. Maximum is 1–3 articles per day. |
| **Evaluation scope** | General scientific relevance only (Phase 4); personalisation using feedback history added in Phase 5 | Keeps Phase 4 simple and testable. Personal preferences are injected into the Gemini prompt once feedback data exists. |
