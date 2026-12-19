# Expense dashboard overhaul

Build a dashboard-first experience before expanding Engram into ideas, notes, and other modules. Deliver and verify one phase at a time.

## Experience

- Open on the current week, with previous-week comparison, total spending, transaction count, average daily spending, and largest expense.
- Show daily spending as a bar chart and category spending as a horizontal bar chart.
- Keep a searchable, independently scrollable expense table visible beneath the dashboard, with sticky headings and row actions.
- Open manual add/edit in a dialog, chat in a drawer, and advanced filters in an on-demand panel. Keep forms and chat closed by default.
- Show three to five contextual insight bullets in a sidebar. Load them independently of the dashboard and refresh them when the applied filters or expense data change.
- Use a matte dark default with a light theme option, Inter or Geist, fine borders, consistent spacing, and responsive layouts.

## Technology and architecture

The frontend uses Bun, Svelte, TypeScript, Vite, Chart.js, and CSS. FastAPI serves the compiled browser assets. The Dockerfile builds them in a Bun stage; the current container build and run remain unverified because the Docker engine was unavailable.

Keep the existing controller → service → repository boundaries. `ExpenseService` owns CRUD and history, `ExpenseFilterService` owns shared filter validation and period resolution, `ExpenseAnalyticsService` owns dashboard calculations, and `ExpenseInsightsService` owns the LLM summary. Reuse the expense repository. Keep controllers thin and register features through the existing module wiring.

## Phase 1 · API and statistics

| Milestone | Deliverable | Verification |
|---|---|---|
| UI.1.1 | Shared filters and period resolution | A fixed clock verifies week-to-date, previous week, month, custom and all-time ranges in Asia/Kolkata. Invalid dates and amounts fail validation. |
| UI.1.2 | `GET /api/expenses/dashboard` | Seeded expenses produce exact metrics, time-series buckets, category totals and comparable prior-period statistics per currency. |
| UI.1.3 | `GET /api/expenses/history` | Unicode search across names and descriptions, filters, ordering, and bounded pagination return the expected rows and matching count. Scrolling loads additional pages without duplicates. |
| UI.1.4 | `POST /api/expenses/insights` | The server calculates the filtered statistics, Ollama selects valid evidence IDs for short bullets, and model errors have a usable fallback. |

All three endpoints use the same filter contract (`period`, `start`, `end`, `category`, `currency`, `min_amount`, `max_amount`, `search`). The default `this_week` is Monday through today in Asia/Kolkata, compared with the equivalent elapsed days last week. `last_week` compares the preceding full weeks. `this_month` is month-to-date, compared with the equivalent days last month, capped at its last day. `custom` requires inclusive start/end dates and compares with the immediately preceding equivalent-length period. `all_time` omits a comparison. Keep currencies separate and calculate statistics over every matching expense before pagination. Reuse integer minor units and existing expense APIs for established callers.

Compute all figures deterministically in the analytics service. Send only server-rendered facts and their evidence IDs to Ollama, using the existing structured-output client. The insight service validates the selected IDs and renders three to five of the known facts, or fewer when there are fewer candidates. Its response includes `source` and `bullets` so the UI can display fallback facts and empty results. Verify empty data, zero comparison baselines, time boundaries, mixed currencies, filter consistency, and unavailable or malformed model responses. Run the existing backend gates and record results for each milestone.

## Phase 2 · Frontend foundation (UI.2 complete)

The Svelte/TypeScript project uses Bun and Vite, shared CSS tokens and a typed HTTP client. The prototype verified API access and Chart.js rendering. UI.2 commit `ffb0bb5`: independent Svelte check reported 0 errors and 0 warnings; build passed (112 modules, 240.05 kB JS); 77 backend tests and Ruff lint and format passed. Synthetic FastAPI page and JS/CSS requests returned 200. Docker engine was unavailable.

The feature oriented structure is recorded in [codebase-map.md](codebase-map.md). The following shows the main composition points.

```text
frontend/src/
  App.svelte
  lib/
    api/
    components/
      AppShell.svelte
      Dialog.svelte
      SearchInput.svelte
    styles/
  features/expenses/
    ExpenseDashboard.svelte
    components/
      MetricCard.svelte
      DashboardOverview.svelte
      SpendingTrend.svelte
      CategoryBreakdown.svelte
      ExpenseTable.svelte
      ExpenseFilters.svelte
      ExpenseFormDialog.svelte
      DeleteExpenseDialog.svelte
      InsightsPanel.svelte
  features/conversation/
    ChatDrawer.svelte
    ConversationResult.svelte
```

Keep pages focused on composition and shared filter state. Components own their own display and local interaction state. Keep HTTP calls and data transformations outside presentation components. Extract reusable components when there are clear common callers.

## Frontend milestones

| Phase | Deliverable | Completion check |
|---|---|---|
| UI.3 · Dashboard and history | Metrics, charts, searchable scrolling table and filters | Default weekly view loads correctly, category selection and applied filters update the dashboard and table, and resetting restores the default period. |
| UI.4 · Expense interactions | Add/edit dialog, row actions and chat drawer | Manual and conversational create, edit, delete and confirmation flows work and refresh the visible data. |
| UI.5 · Insights integration | Sidebar with asynchronous insight loading | Filter changes refresh relevant bullets, stale responses are discarded, and the dashboard remains usable with Ollama unavailable. |
| UI.6 · Polish and verification | Responsive layout and accessibility | User review of final UI pending; additional interactive and polish verification waived. Container startup remains unverified. |

UI.3 commit `18373ba` passed Svelte check, build and backend gates (77 tests). Headless Chrome with 67 synthetic rows verified 62 current week rows, pagination from 50 to 62 unique rows, sticky headings and scrolling, search and metric updates (31 matches), last week (5), custom validation and reset, category filtering (31), and a 390px layout without document overflow. The favicon 404 found during this check was fixed later.

UI.4–5 commit `55a8d9d` implemented add/edit/delete dialogs, timestamp preservation, chat previews and confirmation/cancellation, the insights sidebar, revision refresh and shared filters, responsive layout and a local favicon. Final Svelte check reported 0 errors and 0 warnings; production build passed (140 modules, 283.32 kB JS). Frontend implementation is complete; final visual and functional review is pending with the user.

## Finance overview extension

The finance workspace adds Overview and Income alongside Expenses. Overview shows currency-separated allocation, grouped cash flow, spending breakdown and recent transactions. Investments are recorded as expenses in the investment category. Income is entered manually. Remaining equals income minus spending minus invested and may be negative. Percentages are unavailable without income.

The [concept image](../plans/finance-overview-concept.png) is illustrative. The live navigation contains Overview, Expenses and Income. Live deployment verified the stopped data-directory backup and hash, v3 to v4 migration with expense count preserved and the incomes table present, and SQLite quick_check before and after. Localhost health, app, finance overview and income endpoints returned 200. Final user visual and functional review is pending.

## Implementation workflow

The primary maintainer coordinates each phase, defines shared contracts, and reviews integration. Use lighter-model implementation agents for independent tasks with clear file ownership. Use a separate verification agent for test evidence and review. For example, after the filter contract is established, dashboard analytics and paginated history can be developed in parallel. Once the frontend foundation is ready, charts, the expense table, and dialogs/drawers can be delegated independently against the same component and API contracts.

Close each milestone with observed checks, unresolved items, codebase-map updates for structural changes, and a local commit. Update the changelog at milestone boundaries. Begin the next phase after reviewing the current phase's results.

### Theme refinement

Semantic CSS tokens cover the dashboard and native controls. The header toggle persists the selected theme in localStorage under `engram-theme`; Chart.js colors follow the active theme. Svelte check reported 0 errors and warnings, the production build passed, and the existing service returned HTTP 200 on refresh of `/`. No additional browser verification was performed.

### UI polish

The dark and light palettes use cool graphite and periwinkle. Shared primary, ghost and destructive button styles establish action hierarchy. Table actions align right, filters show active state with cancel/apply controls, and metrics use tabular numbers. The favicon matches the palette. Svelte check and production build passed; the live root returned HTTP 200.
