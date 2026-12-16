# Engram

Build a local-first assistant that captures and retrieves personal information through conversation. Start with deterministic expense tracking, then add local language models, ideas and notes, semantic retrieval, memory, and bounded workflows.

- [Phase 0 and architecture](docs/phase-0.md) describes the repository layout, dependency rules, and setup checkpoints.
- [Development roadmap](docs/roadmap.md) breaks the product into independently verifiable milestones.
- [AGENTS.md](AGENTS.md) defines how coding assistants should work in this repository.

Engram keeps the browser application in `frontend/` and the FastAPI application in `backend/`. The frontend uses the backend's HTTP API. Phase 1 provides manual expense tracking through the local API and browser interface.

The backend uses async FastAPI controller methods, Pydantic DTOs, service classes and SQLAlchemy ORM repositories, with features assembled in `module/`. Services own transactions; async SQLite access uses aiosqlite. Existing SQLite migrations remain in `storage/`. All records live in one local SQLite database; later search uses FTS5 and, when needed, a SQLite vector extension. AI tools will call the same services through an in-process registry. MCP is optional for external hosts.

- [Phase 1 plan and evidence](docs/phase-1.md)
- [Changelog](CHANGELOG.md) records milestone outcomes.

## Local development (Windows PowerShell)

```powershell
uv sync --project backend
uv run --project backend uvicorn engram.main:app --host 127.0.0.1 --port 8000
uv run --project backend pytest backend/tests -q
uv run --project backend ruff check backend
uv run --project backend ruff format --check backend
```

Open the [local Engram app](http://127.0.0.1:8000/) after starting the server. Data defaults to the ignored `data/engram.db`; set `ENGRAM_DB_PATH` to choose another SQLite file. Expenses use fixed categories and INR, USD, EUR or GBP (INR by default), stored as integer minor units. Currency totals are always separate; no conversion is performed.

The API accepts an ISO date (midnight Asia/Kolkata) or a timezone-aware datetime and stores UTC. Date filters include the entire local day. The browser edits dates; changing other fields preserves an existing timestamp. History supports name substring, category, currency, inclusive amount and date ranges, and date order. Overall and selected-month statistics use Kolkata calendar months. Averages round half up to the nearest minor unit. Empty groups have no average or extrema; a missing previous month has no percentage change. Selected months with prior spending but no current spending report zero and a -100% change.

On first startup after upgrading, schema version 1 is migrated atomically. IDs and descriptions survive; names use the description or original category. Known category aliases are mapped to fixed categories; other values become `other`, and every original category is retained in `legacy_category`. Back up the database before upgrading.
