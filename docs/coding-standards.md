# Coding Standards

Target engineering standards for Engram, following an **inverted trust pyramid**: enforce rules through **architecture, types, linters, and tests** rather than prose. When refactoring or adding features, align code with these standards.

## 1. Architecture & Layer Boundaries

- **Strict dependency direction:** `controllers/` -> `services/` -> `domain_model/repositories/` -> `domain_model/models/`.
- **Keep `frontend/` and `backend/` decoupled:** Browser code communicates with the backend exclusively over the HTTP API.
- **Controllers (`controllers/`):** Thin HTTP adapters only. Parse requests, inject services via FastAPI `Annotated[..., Depends(...)]`, delegate to one service method, and return DTOs. Never open DB sessions, write queries, or return ORM models.
- **Services (`services/`):** Own business rules, cross-field validation, ORM -> DTO mapping, and transaction boundaries (`async with self.database.sessions() as session, session.begin():`). Never leak SQLAlchemy ORM instances to controllers or callers.
- **Class-based, asynchronous application layers:** Implement controllers, services and repositories as classes. Use `async def` and `await` for request handlers, database operations and model calls. Keep pure calculations and query construction in synchronous methods.
- **Repositories (`domain_model/repositories/`):** Accept an injected `AsyncSession`. Use SQLAlchemy 2.0 `select()` / `scalars()` exclusively (ban legacy `session.query()`). Call `flush()` only — never `commit()` or `rollback()`.
- **Domain model layout (`domain_model/`):** Split by domain across `models/`, `dtos/`, and `repositories/`. Never create generic `models.py` or `domain_model.py` files.
- **Composition root (`module/`):** Assemble and register features in `module/<feature>.py`. Keep `main.py` restricted to app startup, lifespan, `/health`, and static mounts.
- **AI tool parity:** Route AI tools through the same application services via an in-process registry; treat MCP strictly as an optional external adapter.

## 2. Python, Typing & Pydantic v2

- **Python >= 3.11 idioms:** Use `X | Y` unions, `StrEnum`, and `zoneinfo.ZoneInfo`.
- **Complete type annotations:** Annotate all function parameters and return types across controllers, services, repositories, and helpers.
- **Pydantic v2 standards:**
  - Use `model_config = ConfigDict(from_attributes=True)` (not raw dicts or v1 `class Config`).
  - Convert ORM models via `Model.model_validate(orm_obj)` (never `from_orm()`).
  - Prefer declarative `Field(...)` constraints for shape bounds; use `@field_validator` / `@model_validator` for domain normalization and multi-field invariants.
- **Imports:** Keep all imports at the top of each file, ordered stdlib -> third-party -> `engram.*` (enforced by Ruff `I`).
- **Error handling:** Raise specific domain exceptions from `domain_model/errors.py` and map them centrally in `controllers/errors.py`. Never raise `HTTPException` inside services or repositories.
- **Function design:** Keep functions small and single-purpose with shallow nesting and early returns. Deduplicate shared logic into helpers; handle variants via mappings/tables instead of `if/elif` chains.

## 3. Money & Timezone Integrity

- **Money:** Persist amounts as integer minor units and use `Decimal` with `ROUND_HALF_UP` for all parsing, averages, and percentages. Never use `float` for monetary arithmetic or combine/convert distinct currencies.
- **Dates & timezones:** Require timezone-aware `datetime` inputs or explicit ISO dates converted at `Asia/Kolkata` midnight. Always persist UTC ISO-8601 (`Z`); reject naive `datetime` values.

## 4. SQLite, Migrations & Retrieval (`storage/`)

- **Single local database:** Store all primary records, FTS5 tables (Phase 5), and local vector indexes (evaluate Vec1 when needed) in one SQLite database. Keep derived search indexes rebuildable and `data/` out of Git.
- **Required SQLite pragmas:** Configure every connection (sync and async) on connect with:
  - `PRAGMA journal_mode = WAL;`
  - `PRAGMA synchronous = NORMAL;`
  - `PRAGMA busy_timeout = 5000;`
  - `PRAGMA foreign_keys = ON;`
- **Connection parity:** Register custom SQLite functions (e.g., `casefold`) identically in both `storage/database.py` and `storage/sqlite.py`.
- **Atomic migrations:** Keep schema migrations in `storage/` wrapped in `BEGIN IMMEDIATE` with `PRAGMA user_version` updates.

## 5. Frontend (`frontend/`)

- **Svelte and TypeScript:** Compose feature components in `src/features/`; keep shared UI in `src/lib/components/`. Type API data and component inputs. Keep local interaction state in components and shared filters and refresh state in the dashboard.
- **Styles:** Use component scoped CSS and shared tokens in `src/lib/styles/global.css`.
- **Single HTTP client:** Route backend calls through `src/lib/api/client.ts` using relative `/api/...` paths.
- **XSS prevention:** Use Svelte text interpolation; never render untrusted content with `{@html}`.
- **Request safety:** Disable submit buttons while requests are in flight, discard stale asynchronous responses, and render errors in accessible status/alert regions.
- **Frontend gates:** Run `bun run check` and `bun run build` from `frontend/`.

## 6. Comments, Tests & Mechanical Enforcement

- **Comments:** Explain *why* only for non-obvious invariants; never comment *what* code does or leave stale rationale behind. Preserve unrelated existing docstrings/comments when editing existing code.
- **Testing:**
  - Isolate every test with a disposable `tmp_path` SQLite database and synthetic fixtures only.
  - Prefer async ASGI tests (`httpx.AsyncClient` + `ASGITransport`) over deprecated sync wrappers when updating/adding endpoint tests.
  - Verify persisted SQLite state for every write test, plus business rules, failure modes, and migration upgrade/rollback paths.
  - For LLM/prompt milestones, run versioned eval cases and record model configuration and resource usage.
- **Enforce via tooling:** Convert recurring review corrections into Ruff rules (`backend/pyproject.toml`) or Pytest assertions rather than adding prose warnings. Run all gates before finishing any code change:
  ```powershell
  uv run --locked --project backend pytest backend/tests -q
  uv run --project backend ruff check backend
  uv run --project backend ruff format --check backend
  ```
