# Codebase & Feature Map

Strictly **what is where** and **what was learned**. Read this before grepping or opening files.

## What Is Where

### Backend (`backend/src/engram/`)

| Path | Responsibility | Key symbols |
|---|---|---|
| `main.py` | App factory, lifespan, `/health`, static `/` | `create_app()`, `app` |
| `config.py` | DB path lookup (`ENGRAM_DB_PATH`) | `database_path()`, `DEFAULT_DB` |
| `module/finance.py` | Income and finance overview registration | `register()` |
| `controllers/income.py`, `controllers/finance_analytics.py` | Income CRUD and finance overview HTTP endpoints | `IncomeController`, `FinanceAnalyticsController` |
| `services/income.py`, `services/finance_analytics.py` | Income transactions and currency-separated allocation analytics | `IncomeService`, `FinanceAnalyticsService` |
| `domain_model/dtos/income.py`, `domain_model/dtos/finance_overview.py` | Income, filter and overview contracts | `IncomeInput`, `FinanceFilters`, `FinanceOverview` |
| `domain_model/models/income.py`, `domain_model/repositories/income.py` | Async income persistence | `Income`, `IncomeRepository` |
| `module/expenses.py` | Expense feature wiring | `register()` |
| `controllers/expenses.py` | `/api/expenses` HTTP endpoints | `ExpenseController` |
| `controllers/expense_analytics.py` | `/api/expenses/dashboard` HTTP endpoint | `ExpenseAnalyticsController` |
| `controllers/expense_insights.py` | `/api/expenses/insights` HTTP endpoint | `ExpenseInsightsController` |
| `controllers/errors.py` | Domain error -> HTTP status mapping | `register_exception_handlers()` |
| `services/expenses.py` | Expense rules, transactions, stats, DTO mapping | `ExpenseService` |
| `domain_model/models/expense.py` | SQLAlchemy `expenses` table | `Base`, `Expense` |
| `domain_model/dtos/expense.py` | Public API & stats DTOs | `ExpenseInput`, `ExpenseOutput`, `ExpenseHistory`, `ExpenseStats`, `MonthlyExpenseStats` |
| `domain_model/dtos/expense_query.py` | Service -> repository DTOs | `ExpenseValues`, `ExpenseQuery` |
| `domain_model/dtos/expense_filters.py` | Shared dashboard, history and insights filter DTOs | `ExpenseFilters`, `ExpensePeriod`, `ResolvedExpenseFilters` |
| `domain_model/dtos/expense_history.py` | Paginated history filters, cursor and response | `ExpenseHistoryFilters`, `ExpenseHistoryCursor`, `ExpenseHistoryPage` |
| `services/expense_filters.py` | Period resolution and shared filter validation | `ExpenseFilterService.resolve()` |
| `services/expense_analytics.py` | Per-currency dashboard metrics and comparisons | `ExpenseAnalyticsService.dashboard()` |
| `domain_model/dtos/expense_dashboard.py` | Dashboard response, currency statistics, and trend buckets | `ExpenseDashboard`, `DashboardCurrencyStats`, `ExpenseTrendBucket` |
| `services/expense_insights.py` | Deterministic expense facts and Ollama selection with fallback | `ExpenseInsightsService.insights()` |
| `domain_model/dtos/expense_insights.py` | Insight bullets, response source, model evidence selection | `ExpenseInsights`, `ExpenseInsightBullet`, `InsightSelection` |
| `domain_model/repositories/expense.py` | Async expense queries | `ExpenseRepository` |
| `domain_model/expense_values.py` | Enums, minor units, timezone helpers | `LOCAL`, `Category`, `Currency`, `minor_units()`, `utc_text()` |
| `domain_model/errors.py` | Domain exceptions | `ExpenseValidationError`, `ExpenseNotFoundError` |
| `storage/database.py` | Async engine & session factory | `Database` |
| `storage/sqlite.py` | Sync SQLite connect, DDL, migrations | `connect()`, `create_schema()`, `migrate()` |

### Frontend, Tests & Packaging

| Path | Responsibility | Notes |
|---|---|---|
| `frontend/index.html`, `src/main.ts`, `src/App.svelte` | Browser entry and overlay composition | Mounts the app; expense mutations increment the refresh revision |
| `frontend/src/lib/api/client.ts` | Typed HTTP client | Relative API paths, request errors and response types |
| `frontend/src/lib/components/` | Shared UI | `AppShell`, `Dialog`, `SearchInput` |
| `frontend/src/lib/styles/global.css`, `src/lib/format.ts` | Shared tokens and formatting | Component styles stay in Svelte files |
| `frontend/src/features/finance/` | Overview composition and charts | `FinanceOverview`, `FinanceMetricCards`, `CashFlowChart`, `SpendingBreakdown`, `RecentTransactions`, `IncomeAllocation` |
| `frontend/src/features/income/` | Manual income page and dialogs | `IncomePage`, `IncomeFormDialog`, `DeleteIncomeDialog` |
| `frontend/src/lib/components/PeriodCurrencyFilters.svelte` | Shared period and currency controls | Used by finance pages |
| `frontend/src/features/expenses/ExpenseDashboard.svelte` | Dashboard composition | Shared filters, requests, pagination, refresh and cancellation |
| `frontend/src/features/expenses/components/` | Dashboard UI | `DashboardOverview`, `MetricCard`, `SpendingTrend`, `CategoryBreakdown`, `ExpenseFilters`, `ExpenseTable`, `InsightsPanel`, `ExpenseFormDialog`, `DeleteExpenseDialog` |
| `frontend/src/features/expenses/components/ExpenseBatchDialog.svelte` | Manual batch expense entry | Each new row inherits the preceding row's date and currency |
| `frontend/src/features/conversation/` | Chat drawer and structured results | `ChatDrawer`, `ConversationResult` |
| `frontend/vite.config.ts`, `frontend/package.json`, `frontend/bun.lock` | Build and dependency configuration | Vite builds to `dist/`; dev server proxies `/api` to port 8000 |
| `backend/tests/conftest.py` | Per-collection & per-test DB isolation | Sets temp `ENGRAM_DB_PATH` |
| `backend/tests/test_health.py` | `/health` check | `TestClient` |
| `backend/tests/test_expenses.py` | CRUD, filters, stats, migrations, boundaries | `TestClient` + direct `ExpenseService` |
| `backend/tests/test_expense_filters.py` | Fixed-clock periods, inclusive local date bounds and Unicode search | `ExpenseFilterService`, `ExpenseRepository` |
| `backend/tests/test_expense_dashboard.py` | Dashboard API, metrics, comparisons, read snapshot, and trend granularity | `ExpenseAnalyticsService`, async ASGI |
| `backend/tests/test_expense_history.py` | History API, filters, cursor pagination, legacy history and dashboard parity | Async ASGI |
| `backend/tests/test_expense_insights.py` | Insight grounding, privacy of expense text, model failures and endpoint validation | Fake Ollama + async ASGI |
| `backend/eval/insights-v1.json`, `backend/eval/run_insights.py` | Fixed-date local Ollama insight selection evaluation | Run with `uv run --locked --project backend python backend/eval/run_insights.py` |
| `backend/pyproject.toml` | Python deps & Ruff config | Python `>=3.11`, Ruff `E4, E7, E9, F, I` |
| `Dockerfile`, `compose.yaml` | Container build & local deployment | `./data:/data`, configurable `PYTHON_VERSION` |

## Feature Map

- Manual batch entry uses `POST /api/expenses/batch` with a non-empty array of expense inputs. The controller validates every input and `ExpenseService.create_many` commits them in one transaction.

- **Finance UI (`/`):** Overview, Expenses and Income navigation. Overview defaults to this month, Expenses to this week. Sidebar actions follow the active page.
- **Income API:** `GET /api/incomes`, `POST /api/incomes`, `GET /api/incomes/{id}`, `PUT /api/incomes/{id}`, `DELETE /api/incomes/{id}`.
- **Finance overview API:** `GET /api/finance/overview` returns currency-separated income, spending, investment and remaining amounts, allocation percentages, trends and recent activity.
- **Expenses UI (`/`):** Served by `main.py:index()` from `frontend/dist`; assets use `/static`. The overview, table and insights share applied filters. Add/edit/delete and chat open on demand.
- **Expenses API (`/api/expenses`):** `POST /`, `GET /`, `GET /dashboard`, `GET /history`, `POST /insights`, `GET /stats/overall`, `GET /stats/month/{month}`, `GET /{id}`, `PUT /{id}`, `DELETE /{id}`.
- **Health (`/health`):** `GET /health` -> `{"status": "ok"}`.

## What Was Learned (Gotchas)

- **Finance allocation:** Investment is an expense category. Overview spending excludes it; remaining is income minus spending minus invested and may be negative. Zero income yields null percentages. Currencies are never converted. Overview reads both ledgers in one SQLite snapshot.
- **Finance presentation:** The local Geist and Geist Mono fonts and pinned `@lucide/svelte` support the workspace UI. The concept image at `plans/finance-overview-concept.png` uses illustrative data. Ideas and Notes are future concepts.

- **Import-time app init:** `main.py` instantiates `app = create_app()` on import; `conftest.py` sets `ENGRAM_DB_PATH` before collection and per test so tests never touch `data/engram.db`.
- **Dual `casefold` UDF:** Both `storage/database.py` (`aiosqlite`) and `storage/sqlite.py` (`sqlite3`) register Python `str.casefold` on connect for Unicode substring filtering.
- **Migration schema (`user_version = 4`):** `storage/sqlite.py` uses `BEGIN IMMEDIATE` + `PRAGMA user_version` (not Alembic). v1 -> v2 maps category aliases, defaults unknown ones to `other`, and preserves the original in `legacy_category`. v3 -> v4 adds income and preserves expense rows and the AUTOINCREMENT high-water mark atomically.
- **Kolkata dates & edit preservation:** Date-only inputs mean midnight `Asia/Kolkata` (`tzdata` needed on Windows) stored as UTC `Z`. `ExpenseFormDialog.svelte` preserves the original timestamp when the local day is unchanged.
- **Frontend build:** FastAPI returns 503 at `/` when `frontend/dist/index.html` is absent. Build with Bun before serving; the Dockerfile builds assets in a Bun stage.
- **Async UI:** Dashboard, history and insights requests are independently cancelled when filters change. History cursors must be used with the same filters and order.
- **Stats edge cases:** `response_model_exclude_unset=True` omits monthly delta keys from overall stats. A month with zero spend after a non-zero previous month returns `total_minor: 0` and `delta_percent: -100.0`.
- **Dashboard filters:** `ExpenseFilterService.resolve()` returns inclusive local date periods and exclusive UTC repository query bounds for current/comparison periods. `ExpenseRepository.history_select()` shares predicates; `search` matches name or description, while the legacy `name` filter matches name only.
- **Dashboard metrics:** Current and comparison rows share an explicit SQLite read transaction. Average daily spending uses inclusive period days (for all-time, earliest through latest matching date across currencies). Trend buckets use local calendar days up to 31 days, months up to 1,830 days, and years for longer ranges. Empty buckets are zero-filled; comparison amounts are omitted for all-time.
- **Paginated history:** `GET /api/expenses/history` uses shared filters plus `order`, `limit` (default 50, maximum 100), and optional opaque `cursor`. The response provides `expenses`, `total_count` before the cursor, and nullable `next_cursor`. The count and page share a SQLite read snapshot; cursor ordering uses `(expense_date, id)` to handle equal timestamps deterministically. Send the same filters and order with each page request.
- **Dashboard insights:** `POST /api/expenses/insights` accepts `ExpenseFilters` as JSON and returns `source` (`model`, `fallback`, or `empty`) and `bullets` (`evidence_id`, `text`). Analytics produces the filtered figures, and Ollama receives only server-rendered facts and selects their IDs. Unknown IDs, duplicates, invalid counts and model failures use the deterministic order. Empty results skip Ollama.
- **Insights eval:** `qwen2.5:3b` digest `357c53fb659c`, Q4_K_M, 3.1B parameters, 1.9 GB disk and 2.2 GB Ollama GPU allocation (100% GPU, 4096 context). Five synthetic cases passed 25/25 source, cardinality, uniqueness, grounding and currency checks. Cold model case 7.94 s, warm 0.78–0.97 s. RTX 4060 Laptop GPU sampled at 922 MiB used unloaded and 3,042 MiB loaded of 8,188 MiB. The dataset measures only this synthetic selection baseline.
- **Live SQLite backup trap:** Stop all app/container processes before copying `data/` so journal/WAL files stay consistent.


## Natural-language capture


- `services/ollama.py`: lazy structured Ollama requests; URL and model come from `ENGRAM_OLLAMA_URL` and `ENGRAM_OLLAMA_MODEL`.
- `services/capture.py`, `domain_model/dtos/capture.py`, `controllers/capture.py`: extraction, preview DTOs, and `/api/capture/preview` / `/api/capture/save`. Preview never writes; save validates all records before one transaction.
- `services/capture_grounding.py` checks decimal prices against user text for both capture and chat. Dates, explicit notes and `#ID` references are excluded. A chat draft keeps the latest price reply in `amount_source` independently of the original expense text.
- `batch_parts()` detects multiple purchases even if the model returns one row. `ground_batch()` checks names, prices, currencies and dates in source order. An unverified batch creates no partial draft or confirmation. See `backend/tests/test_capture_batch.py` for dropped, duplicated and mismatched items.
- `backend/eval/capture-v1.json` and `backend/eval/run_capture.py`: synthetic fixed-date evaluation.
- Missing currency defaults to INR and missing date to today in Asia/Kolkata. Both are displayed. The shared `services/natural_dates.py` parser resolves English dates, ISO dates, unambiguous slash dates, today and yesterday. An omitted year defaults to the current year, and future, unsupported or ambiguous dates require clarification.

- Local eval on 2026-12-18: `qwen2.5:3b` digest `357c53fb659c`, Q4_K_M, 1.9 GB disk, 2.2 GB Ollama GPU allocation; six synthetic cases scored 37/37 field/status checks and 6/6 exact cases. Cold first request 4.70 s; warm requests 1.25–1.97 s. This small dataset does not establish general accuracy.


## Conversation

- `services/tools.py`: allowlisted typed dispatcher; create shares `ExpenseService.create_many` with capture save.
- `services/conversation.py`, `domain_model/dtos/conversation.py`, `controllers/conversation.py`: the existing intent router and argument extraction, deterministic expense tools, `/api/conversation` and `/api/conversation/confirm`. Pass back `conversation_id` to continue a draft or refine a read. `active_confirmation` identifies a retained preview when the latest response has no new token.
- Conversation state is bounded, in process and expires after five minutes of inactivity. Each state serializes its turns and confirmation. A corrected preview replaces its token. The drawer binds the confirmation controls to the matching preview card.
- For an ambiguous edit or deletion, `#ID` selects a displayed candidate in the same chat. Selection checks that the row still matches the displayed snapshot and uses the existing confirmation flow. A fresh expense mutation replaces the pending selection or preview.
- Confirmation tokens are in-process, bounded, single-use and expire after five minutes. Edits/deletes compare the full preview snapshot and mutate under SQLite `BEGIN IMMEDIATE`. Migration v3 preserves rows and uses AUTOINCREMENT to prevent ID reuse.
- List and total tools share the natural-date parser with capture and resolve inclusive ranges deterministically. Unsupported temporal phrases prompt clarification. Date filtering must never silently broaden an explicitly dated query.
- Unambiguous dated expense-history questions can use the read-only dispatcher directly. Other requests go through the model intent and argument schemas. A fixed-date regression covers informal wording and punctuation in a request for expenses on 18 December.
- `backend/eval/conversation-v1.json` / `run_conversation.py`: disposable seeded fixed-clock model evaluation. Qwen 2.5 3B Q4_K_M local run: 26/26 checks and 8/8 exact synthetic cases, warm 0.58–1.88 seconds; this small dataset does not establish general reliability.
- `backend/eval/conversation-v2.json` / `run_conversation_v2.py`: fixed-clock conversations that check descriptions, short replies, preview replacement, confirmation and ledger effects. Each case uses its own disposable database.
- `backend/eval/run_a2_tool_selection.py`: runs 16 identical raw tool-decision cases on the two installed comparison models. Pass the A.2 `backend/src` directory from `b77da29` with `--source`. `--schema archived` uses the original shared arguments and `--schema discriminated` selects the per-operation schema. The benchmark stops before tool dispatch or ledger access.
- [A.2 capture experiment](roadmap.md#a2-capture-experiment) — compare `--prompt archived` (default) and `--prompt missing-amount` with `--schema discriminated --show-raw`. The latter prompt adds one system sentence. `backend/tests/test_a2_tool_selection.py` checks outgoing request differences offline.
- [A.2 category experiment](roadmap.md#a2-nullable-category-experiment) — use `--schema category-enum --prompt archived` to constrain only the draft category sent to Ollama. Both arms score against the original discriminated validator. `backend/tests/test_a2_tool_selection.py` checks the schema difference.
- `score()` checks the wording of a nonempty `capture_partial` question but permits omission. Read the printed `READINESS` per model. A completed run can exit zero with failing scores.
- `backend/eval/conversation-a3.json` / `run_conversation_a3.py`: supplemental cases for shorthand capture, draft corrections and scoped query refinements.
- `backend/eval/conversation-a4.json` / `run_conversation_a4.py`: supplemental cases for short candidate selection and exact ledger effects for edits and deletes.
- `backend/eval/conversation-a5-a6.json` / `run_conversation_a5_a6.py`: fixed-clock disposable-ledger checks for numeric notes, quantities, a confirmed batch and an unpriced item. Run with `uv run --locked --project backend python backend/eval/run_conversation_a5_a6.py`.

**Dashboard theme:** Semantic CSS variables supply component colors and native color scheme. The header theme toggle stores the selection in localStorage as `engram-theme`; Chart.js colors follow the active theme. Dark is the default.

- **Dashboard styling:** Shared primary, ghost and destructive button styles and theme tokens keep dashboard actions consistent across dark and light modes.
