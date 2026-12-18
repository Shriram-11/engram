# Codebase & Feature Map

Quick lookup for **what is where** and **what was learned** so agents do not scan the whole repository on every task.

## What Is Where

### Backend (`backend/src/engram/`)

| Path | Owns | Key symbols / notes |
|---|---|---|
| `main.py` | App factory, lifespan, `/health`, static `/static` + `/` | `create_app(path=None)` and module-level `app = create_app()` |
| `config.py` | Runtime config | `database_path()` reads `ENGRAM_DB_PATH` (default `data/engram.db`) |
| `module/expenses.py` | Feature composition root | `register(app, database)` wires `ExpenseController(ExpenseService(database))` |
| `controllers/expenses.py` | HTTP routes under `/api/expenses` | `ExpenseController`: `create`, `history`, `overall`, `monthly`, `get`, `update`, `delete` |
| `controllers/errors.py` | Domain exception -> HTTP status mapping | `ExpenseValidationError` -> `422`, `ExpenseNotFoundError` -> `404` |
| `services/expenses.py` | Business rules, transactions, stats, ORM->DTO mapping | `ExpenseService`; accepts `repository_factory` for injection |
| `domain_model/models/expense.py` | SQLAlchemy 2.0 ORM table | `Base`, `Expense` (`expenses` table) |
| `domain_model/dtos/expense.py` | API & stats Pydantic v2 DTOs | `ExpenseInput`, `ExpenseOutput`, `ExpenseHistory`, `ExpenseStats`, `MonthlyExpenseStats`, `CurrencyStats`, `MonthlyTotal` |
| `domain_model/dtos/expense_query.py` | Internal service->repo DTOs | `ExpenseValues`, `ExpenseQuery` |
| `domain_model/repositories/expense.py` | Async SQLAlchemy queries (`flush` only) | `ExpenseRepository`: `get`, `create`, `update`, `delete`, `history` |
| `domain_model/expense_values.py` | Shared enums, money & timezone helpers | `LOCAL` (`Asia/Kolkata`), `Category`, `Currency`, `minor_units()`, `utc_text()` |
| `domain_model/errors.py` | Domain exceptions | `ExpenseValidationError`, `ExpenseNotFoundError` |
| `storage/database.py` | Async engine + session factory | `Database` (`sqlite+aiosqlite`, registers `casefold` UDF on connect) |
| `storage/sqlite.py` | Sync connection, schema DDL, atomic migrations | `connect()`, `create_schema()`, `migrate()` (`PRAGMA user_version = 2`) |

### Tests, Frontend & Runtime

| Path | Owns | Notes |
|---|---|---|
| `backend/pyproject.toml` | Dependencies, build, Ruff lint config | Python `>=3.11`, Ruff rules `E4, E7, E9, F, I` |
| `backend/tests/conftest.py` | Test DB isolation | Sets temp `ENGRAM_DB_PATH` at collection time and per test |
| `backend/tests/test_health.py` | Health endpoint smoke test | `test_health` |
| `backend/tests/test_expenses.py` | CRUD, filters, stats, migrations, layer boundaries | Uses `TestClient` + direct async `ExpenseService` checks |
| `frontend/index.html` | Single-page UI markup | Expense form, filter form, history list, overall & monthly insights |
| `frontend/app.js` | Vanilla ES module client & DOM rendering | Calls `/api/expenses` via `request()`; no build step |
| `frontend/style.css` | Page layout & styling | Loaded from `/static/style.css` |
| `Dockerfile`, `compose.yaml` | Container image & local deployment | Mounts `./data:/data`, `ENGRAM_DB_PATH=/data/engram.db`, configurable `PYTHON_VERSION` |

## Request & Dependency Flow

```text
frontend/app.js (HTTP JSON)
  -> controllers/expenses.py (FastAPI APIRouter, Pydantic validation)
  -> services/expenses.py (business rules, async session/transaction, ORM -> DTO)
  -> domain_model/repositories/expense.py (SQLAlchemy select/flush, returns ORM Expense)
  -> storage/database.py -> SQLite (data/engram.db)
```

Future AI tools (Phase 3+) will invoke `ExpenseService` (and future services) through an in-process registry rather than duplicating logic or going through HTTP.

## Feature Map

### Expenses (`/` and `/api/expenses`)
- **Reach:** Start backend (`uv run --project backend uvicorn engram.main:app --host 127.0.0.1 --port 8000`) and open `http://127.0.0.1:8000/`.
- **API endpoints:**
  - `POST /api/expenses` (`201`) -> `ExpenseOutput`
  - `GET /api/expenses` (`start`, `end`, `category`, `currency`, `name`, `min_amount`, `max_amount`, `order`) -> `ExpenseHistory`
  - `GET /api/expenses/stats/overall` -> `ExpenseStats`
  - `GET /api/expenses/stats/month/{month}` (`YYYY-MM`) -> `MonthlyExpenseStats`
  - `GET /api/expenses/{identifier}`, `PUT /api/expenses/{identifier}`, `DELETE /api/expenses/{identifier}` (`204`)
- **UI selectors (`frontend/index.html` / `frontend/app.js`):**
  - Create/edit form: `#expense-form`, `#form-title`, `#save`, `#cancel`, `#form-message`
  - Filters & list: `#filters`, `#clear`, `#summary`, `#list-message`, `#list`
  - Insights: `#overall`, `#month`, `#monthly`
- **Verify:** `uv run --locked --project backend pytest backend/tests -q`

### Health (`/health`)
- **Reach:** `GET /health` -> `200 {"status": "ok"}`.
- **Verify:** Covered by `backend/tests/test_health.py`.

## What Was Learned (Gotchas & Invariants)

- **Import-time app creation:** `backend/src/engram/main.py` creates `app = create_app()` at import time. Because `conftest.py` sets `ENGRAM_DB_PATH` before collection and per test, do not bypass `database_path()` or cache `DEFAULT_DB` before test fixtures run.
- **Dual `casefold` registration:** SQLite has no built-in Unicode `casefold`. Both `storage/database.py` (async `aiosqlite`) and `storage/sqlite.py` (sync `sqlite3`) register Python `str.casefold` as a deterministic 1-arg SQLite function. Keep both in sync if connection setup changes.
- **Atomic schema migrations:** `storage/sqlite.py:migrate()` uses raw `sqlite3` with `BEGIN IMMEDIATE` and `PRAGMA user_version` (currently `2`), not Alembic. v1 -> v2 preserves IDs/descriptions, maps known category aliases, defaults unknown ones to `other`, and stores original category in `legacy_category`.
- **Dates & timezones:** Date-only inputs represent midnight `Asia/Kolkata` (`tzdata` is required on Windows); `utc_text()` validates tz-awareness and stores UTC ISO-8601 ending in `Z`. In `frontend/app.js`, editing an expense without changing the local calendar date intentionally sends `originalDate` to preserve the exact UTC timestamp.
- **Money & rounding:** Store integer minor units (`amount_minor`, `1..1000000000` major units, max 2 decimals). Compute averages and percentage deltas with `Decimal` + `ROUND_HALF_UP`. Never combine or convert between `INR`, `USD`, `EUR`, and `GBP`.
- **Optional unset fields in stats:** `ExpenseController` sets `response_model_exclude_unset=True` on `/api/expenses`, `/stats/overall`, and `/stats/month/{month}` so overall stats omit monthly-only delta fields (`previous_total_minor`, `delta_minor`, `delta_percent`) unless set.
- **Monthly empty-period semantics:** A selected month with zero expenses but non-zero spending in the immediately preceding calendar month reports `total_minor: 0` and `delta_percent: -100.0` for that currency.
- **SQLite backup safety:** Never copy `data/engram.db` while the server or container is running; stop all processes first so journal/WAL files stay consistent.
