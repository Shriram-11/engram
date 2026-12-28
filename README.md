# Engram

Build a local-first assistant that captures and retrieves personal information through conversation. Start with deterministic expense tracking, then add local language models, ideas and notes, semantic retrieval, memory, and bounded workflows.

- [Docs index](docs/README.md) routes coding agents by task (progressive disclosure) without loading all docs upfront.
- [Codebase & feature map](docs/codebase-map.md) records what lives where, UI/API entry points, and learned invariants.
- [Coding standards](docs/coding-standards.md) documents stack conventions and mechanical verification checks.
- [Phase 0 and architecture](docs/phase-0.md) describes the repository layout, dependency rules, and setup checkpoints.
- [Development roadmap](docs/roadmap.md) breaks the product into independently verifiable milestones.
- [AGENTS.md](AGENTS.md) defines how coding assistants should work in this repository.

Engram keeps the Svelte browser application in `frontend/` and the FastAPI application in `backend/`. Overview, Expenses and Income use the backend HTTP API for financial summaries, ledgers, insights and conversation.

The backend uses async FastAPI controller methods, Pydantic DTOs, service classes and SQLAlchemy ORM repositories, with features assembled in `module/`. Services own transactions; async SQLite access uses aiosqlite. Existing SQLite migrations remain in `storage/`. All records live in one local SQLite database; later search uses FTS5 and, when needed, a SQLite vector extension. AI tools will call the same services through an in-process registry. MCP is optional for external hosts.

- [Phase 1 plan and evidence](docs/phase-1.md)
- [Changelog](CHANGELOG.md) records milestone outcomes.

## Local development (Windows PowerShell)

Install uv and Bun (the container uses Bun 1.5.0). Ensure `bun` is on your PATH. From the repository root:

```powershell
uv sync --project backend
cd frontend
bun install --frozen-lockfile
bun run check
bun run build
cd ..
uv run --project backend uvicorn engram.main:app --host 127.0.0.1 --port 8000
```

Open [the local app](http://127.0.0.1:8000/). FastAPI serves `frontend/dist` at `/` and its assets under `/static`; a missing build returns 503 at `/`. For live frontend development, keep the API running and run `bun run dev` from `frontend/`. Vite proxies `/api` to port 8000.

Backend checks:

```powershell
uv run --project backend pytest backend/tests -q
uv run --project backend ruff check backend
uv run --project backend ruff format --check backend
```

Data defaults to the ignored `data/engram.db`; set `ENGRAM_DB_PATH` to choose another SQLite file. Expenses use fixed categories and INR, USD, EUR or GBP (INR by default), stored as integer minor units. Currency totals are always separate; no conversion is performed.

The API accepts an ISO date (midnight Asia/Kolkata) or a timezone-aware datetime and stores UTC. Date filters include the entire local day. The browser edits dates; changing other fields preserves an existing timestamp. History supports name substring, category, currency, inclusive amount and date ranges, and date order. Overall and selected-month statistics use Kolkata calendar months. Averages round half up to the nearest minor unit. Empty groups have no average or extrema; a missing previous month has no percentage change. Selected months with prior spending but no current spending report zero and a -100% change.

### Finance overview and income

Overview defaults to this month and combines manual income with expenses. Expenses defaults to this week. Add, edit or delete income on the Income page using its source, date, currency, amount and optional description. Record investments using the investment expense category. The overview excludes investments from spending and calculates remaining as income minus spending minus invested. Remaining may be negative. Percentages are unavailable without income, and each currency is calculated separately. Portfolio values and bank balances are outside the current scope.

The [finance overview concept](plans/finance-overview-concept.png) is an illustrative design reference. The live interface provides Overview, Expenses and Income.

Schema version 4 upgrades version 3 atomically, retaining expense rows and their issued-ID high-water mark and adding the income ledger. Back up before upgrading.

On first startup after upgrading from version 1, the database is migrated atomically. IDs and descriptions survive; names use the description or original category. Known category aliases are mapped to fixed categories; other values become `other`, and every original category is retained in `legacy_category`. Back up the database before upgrading.

## Docker Compose

The Dockerfile builds the frontend in a pinned Bun stage and copies the compiled assets into the Python image.

Install Docker Desktop with Compose, then run `docker compose up --build -d` from the repository root and open http://127.0.0.1:8000/. Stop it with `docker compose down`. The bind mount `./data` holds `engram.db` on the host and survives container rebuilds and removal. The port is bound to localhost.

Before a production upgrade or migration, stop all Engram instances and any other processes accessing the database (including `docker compose down` for the Compose instance), then copy the entire `data` directory to a safe location. Stop all database users again before restoring by replacing `data` with the backup. Never copy a live SQLite database as an ordinary file; stopping all users first ensures journal files are included consistently. Keep backups private.

To trial a Python upgrade, first copy the stopped application data directory into a separate checkout with the Compose files, and run the trial from there so it uses the copied data. Stop the original Compose service first to free port 8000. In the separate checkout, set `$env:PYTHON_VERSION="3.13"` in PowerShell and run `docker compose -p engram-upgrade up --build -d`. Check the app and copied records, then stop the trial with `docker compose -p engram-upgrade down`. The distinct project name keeps the trial separate from the original Compose project. The build argument selects the Python base image; dependencies remain locked. After a successful trial and a fresh production backup, return to the original checkout and run `docker compose up --build -d` to upgrade production. To return to the default Python version, remove the variable with `Remove-Item Env:PYTHON_VERSION` and rebuild. If a schema migration has occurred, stop the app and restore the backup before running an older version; changing the image does not reverse migrations.


### Natural-language capture

Run Ollama locally and install the default model with `ollama pull qwen2.5:3b`. Set `ENGRAM_OLLAMA_URL` (default `http://localhost:11434`) and `ENGRAM_OLLAMA_MODEL` to select it. Compose defaults to `http://host.docker.internal:11434` for a host Ollama server. Manual expense entry works without Ollama. Describe expenses, preview every field and confirm before saving. Missing currency defaults to INR and missing date to the current Asia/Kolkata day, shown in the preview. Review all model-proposed fields: language models can make mistakes. Dates such as 15th December 2026, December 15, 2026, 15/12/2026, ISO dates, today and yesterday are resolved automatically. Ambiguous dates such as 05/06/2026 require clarification. Run the synthetic evaluation with `uv run --project backend python backend/eval/run_capture.py`.


### Conversation

Expense chat can hold a draft while you answer a question. Try “Paid for the cab yesterday,” then “₹450” when it asks for the amount. You can correct the preview with “Actually, ₹480” before saving. Include a separate note such as “Note: airport pickup” when you want a description. A reply like “Just transport” can refine a dated query in the same chat.

If an edit or deletion matches more than one expense, reply with a displayed ID such as `#12` in the same chat. Review the selected expense and confirm the change.

Ask the expense panel to list or total expenses, compare two explicit months (for example, “Compare November 2026 and December 2026”), add expenses, or edit/delete a specific expense (for example, “Delete expense 1”). Edits and deletions show the exact record and require confirmation; ambiguity returns candidate IDs. Create also requires confirmation. Confirmation expires after five minutes, is single-use, and is lost on server restart. Existing manual entry and capture API remain available. Read filters support category, currency, name, and the same date formats as capture, including inclusive ranges such as “List expenses from 1 December 2026 to 18 December 2026”. Unsupported or unclear phrases may require clarification. Model interpretation is fallible: inspect the selected filters and proposed changes before confirmation. The local evaluation can be run with `uv run --project backend python backend/eval/run_conversation.py`.
