# Coding Standards

Engram follows an **inverted trust pyramid**: enforce constraints in **architecture, types, linters, and tests** first, and keep prose rules minimal. Every recurring mistake should become a test or lint rule rather than another paragraph here.

## 1. Architecture & Layer Boundaries

- **Strict dependency direction:** `controllers/` -> `services/` -> `domain_model/repositories/` -> `domain_model/models/`.
  - **Controllers (`controllers/`):** Parse HTTP inputs, call one service method, and raise domain errors. Never open DB sessions, write SQL, or return ORM models.
  - **Services (`services/`):** Own business rules, cross-field validation, ORM -> DTO mapping, and transaction boundaries (`async with self.database.sessions() as session, session.begin():`). Never expose SQLAlchemy models to callers.
  - **Repositories (`domain_model/repositories/`):** Encapsulate SQLAlchemy 2.0 `select()` / `scalars()` queries and `session.flush()`. Never call `session.commit()`, `session.rollback()`, or legacy `session.query()`.
  - **Domain models & DTOs (`domain_model/`):** Keep `models/`, `dtos/`, and `repositories/` split by domain (no generic `models.py` or `domain_model.py`). DTOs use Pydantic v2 (`ConfigDict(from_attributes=True)` or `model_config = {"from_attributes": True}` and `Model.model_validate(orm_obj)`).
  - **Composition root (`module/`):** Wire controllers, services, and database in `module/<feature>.py`; keep `main.py` limited to app creation, lifespan, health, and static mounting.
- **AI-tool readiness:** Put all core rules in services, not controllers, so future in-process AI tools reuse the exact same service methods and transaction guarantees.

## 2. Python, Types & Money/Date Safety

- **Python >= 3.11 style:** Use built-in union syntax (`X | Y`), `StrEnum`, and `zoneinfo.ZoneInfo` (`tzdata`-backed).
- **Imports:** Keep all imports at the top of the file, grouped as standard library, third-party, then `engram.*` (enforced by Ruff `I`).
- **Money:** Always represent money as integer minor units in persistence/stats and `Decimal` (with `ROUND_HALF_UP`) for parsing and arithmetic. Never use `float` for currency amounts or mix currencies.
- **Dates & timezones:** Never accept or construct naive `datetime` objects for persisted records. Convert date-only inputs at `Asia/Kolkata` midnight and store UTC ISO-8601 (`Z`).
- **Error handling:** Raise specific domain exceptions (`domain_model/errors.py`) and map them centrally in `controllers/errors.py`; avoid ad-hoc `HTTPException` responses scattered through services.
- **Code structure:** Keep functions small and single-purpose with early returns. Extract shared logic instead of duplicating branches; handle variants via mappings/tables.

## 3. SQLite & Migrations (`storage/`)

- **Atomic migrations:** Put schema changes in `storage/sqlite.py` inside `BEGIN IMMEDIATE` transactions with an explicit `PRAGMA user_version` bump. Never ship a migration without testing both upgrade data preservation and rollback on failure.
- **Connection parity:** Register custom SQLite functions (like `casefold`) identically on both sync `sqlite3` (`storage/sqlite.py`) and async `aiosqlite` (`storage/database.py`) connections.
- **Concurrency readiness:** When introducing concurrent writers or background tasks, enable `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL`, `PRAGMA busy_timeout=5000`, and `PRAGMA foreign_keys=ON` on connect.
- **Single local DB:** Keep primary records and future FTS5/vector indexes in one SQLite database; treat indexes as rebuildable and keep `data/` ignored in Git.

## 4. Frontend (`frontend/`)

- **Thin HTTP client:** Keep all API calls behind `request()` in `frontend/app.js` using relative `/api/...` paths and explicit JSON error extraction.
- **XSS safety:** Build DOM nodes with `document.createElement` and `.textContent`; never interpolate user-controlled strings into `innerHTML`.
- **Resilient UX:** Disable submit controls while requests are in-flight, preserve existing UTC timestamps when an edit does not change the local date, and display readable validation messages in `role="alert"` / `role="status"` regions.

## 5. Comments & Verification Gate

- **Comments:** Keep comments rare and explain *why* (non-obvious invariants like `conftest.py`'s import-time `ENGRAM_DB_PATH`), never *what* the code already says. Preserve unrelated existing comments/docstrings.
- **Required checks before finishing any code change:**
  ```powershell
  uv run --locked --project backend pytest backend/tests -q
  uv run --project backend ruff check backend
  uv run --project backend ruff format --check backend
  ```
- **Test expectations:** Every new business rule, migration, failure mode, or bug fix requires a targeted test in `backend/tests/` verifying persisted SQLite state for writes.
