# Expense dashboard overhaul

Build a dashboard-first experience before expanding Engram into ideas, notes, and other modules. Deliver and verify one phase at a time.

## Experience

- Open on the current week, with previous-week comparison, total spending, transaction count, average daily spending, and largest expense.
- Show daily spending as a bar chart and category spending as a horizontal bar chart.
- Keep a searchable, independently scrollable expense table visible beneath the dashboard, with sticky headings and row actions.
- Open manual add/edit in a dialog, chat in a drawer, and advanced filters in an on-demand panel. Keep forms and chat closed by default.
- Show three to five contextual insight bullets in a sidebar. Load them independently of the dashboard and refresh them when the applied filters or expense data change.
- Use a neutral palette, Inter or Geist, fine borders, consistent spacing, and responsive layouts.

## Technology and architecture

Preferred frontend stack is Bun, Svelte, TypeScript, Vite, Chart.js, and CSS. Validate it with a small prototype in Phase 2. Keep FastAPI, SQLite, and Ollama and serve the compiled browser assets through the existing container deployment.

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

## Phase 2 · Frontend foundation

Set up the Svelte/TypeScript project with Bun and Vite. Verify the build, API access, chart rendering and Docker integration with a small dashboard prototype. Establish shared CSS tokens and an HTTP client before migrating feature interactions.

Use a feature-oriented component structure. The following is a proposed starting point, with files added as their components become necessary.

```text
frontend/src/
  App.svelte
  lib/
    api/
    components/
      AppShell.svelte
      Dialog.svelte
      Drawer.svelte
      SearchInput.svelte
      DataTable.svelte
    styles/
  features/expenses/
    ExpenseDashboard.svelte
    components/
      MetricCard.svelte
      SpendingTrend.svelte
      CategoryBreakdown.svelte
      ExpenseTable.svelte
      ExpenseFilters.svelte
      ExpenseForm.svelte
      InsightsPanel.svelte
  features/conversation/
    ChatDrawer.svelte
```

Keep pages focused on composition and shared filter state. Components own their own display and local interaction state. Keep HTTP calls and data transformations outside presentation components. Extract reusable components when there are clear common callers.

## Remaining phases

| Phase | Deliverable | Completion check |
|---|---|---|
| UI.3 · Dashboard and history | Metrics, charts, searchable scrolling table and filters | Default weekly view loads correctly, category selection and applied filters update the dashboard and table, and resetting restores the default period. |
| UI.4 · Expense interactions | Add/edit dialog, row actions and chat drawer | Manual and conversational create, edit, delete and confirmation flows work and refresh the visible data. |
| UI.5 · Insights integration | Sidebar with asynchronous insight loading | Filter changes refresh relevant bullets, stale responses are discarded, and the dashboard remains usable with Ollama unavailable. |
| UI.6 · Polish and verification | Responsive layout, accessibility and deployment | Verify desktop and narrow-screen use, keyboard navigation, loading/error/empty states, regression tests, and container startup with existing data. |

## Implementation workflow

The primary maintainer coordinates each phase, defines shared contracts, and reviews integration. Use lighter-model implementation agents for independent tasks with clear file ownership. Use a separate verification agent for test evidence and review. For example, after the filter contract is established, dashboard analytics and paginated history can be developed in parallel. Once the frontend foundation is ready, charts, the expense table, and dialogs/drawers can be delegated independently against the same component and API contracts.

Close each milestone with observed checks, unresolved items, codebase-map updates for structural changes, and a local commit. Update the changelog at milestone boundaries. Begin the next phase after reviewing the current phase's results.
