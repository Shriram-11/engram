# Phase 1 · Manual expenses

## Milestone acceptance

- **1.1:** Start the API and verify its health endpoint and documented commands.
- **1.2:** Create and read an expense in a migrated database; verify reopening and rejected writes.
- **1.3:** Update and delete expenses, including invalid and missing records.
- **1.4:** Verify ordered history, inclusive date and category filters, totals, empty results, and boundaries.
- **1.5:** Use the browser to create, browse, filter, edit and delete an expense and display a validation error.

Use INR and integer paise, date-only expense dates, and Asia/Kolkata for any derived current date. Categories are trimmed text with case-insensitive matching. SQLite is local and configurable; services own transactions. The browser is a separate static frontend served by the application and calls its HTTP API.

## Progress

- 1.1: `uv sync --project backend` succeeded, server started, and health test passed.
- 1.2: Temporary SQLite migration, create/read, reopen persistence and invalid amount verified by pytest.
- 1.3: Update/delete, missing IDs and invalid update verified by pytest.
- 1.4: Seeded totals, ordering, inclusive date boundaries, category filter, empty result and invalid range verified by pytest. `uv run --project backend pytest backend/tests -q`: 3 passed; one upstream TestClient deprecation warning.
- 1.5: Chrome headless browser against a temporary SQLite database passed invalid amount, create, reload, edit, category filter and delete. Backend restart persistence is covered separately.
- Final `uv run --project backend pytest backend/tests -q`: 4 passed; Starlette emits an upstream TestClient deprecation warning. Unicode casefold matching and grouping are consistent. SQLite migration uses an immediate transaction and connections close explicitly.
