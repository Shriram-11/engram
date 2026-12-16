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

## Expense refinement

Expenses have a required name, fixed categories and INR/USD/EUR/GBP currency. Version 1 records migrate atomically, retaining IDs, descriptions and original categories; unknown categories map to `other`. Date-only inputs mean Kolkata midnight, aware datetimes are stored in UTC, and day filters and monthly reports use Kolkata calendar boundaries. The browser preserves an existing timestamp when its date is unchanged. Filter by dates, literal casefolded name, category, currency, amount range and sort direction. Statistics never combine currencies; averages round half up to minor units and month comparisons use the preceding calendar month. The refinement uses `tzdata` for portable timezone rules on Windows.

Verification: `uv run --locked --project backend pytest backend/tests -q` passed 5 tests, with the existing upstream TestClient deprecation warning. Independent synthetic checks covered v1 migration, date and month boundaries, combined filters, sorting, invalid inputs, currency isolation and a -100% monthly change. Chrome verification covered CRUD, validation, combined filters, insights and preservation of an exact timestamp during a name-only edit. The test suite now supplies disposable default database paths during collection and individual tests.
