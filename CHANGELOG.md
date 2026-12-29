# Changelog

## A.6 · Batch integrity

- Capture and chat check each proposed purchase against its own part of the request. Missing items, conflicting prices, swapped dates or currencies and ambiguous batch notes prompt clarification. A failed batch leaves no partial draft to confirm.
- A clear currency in the request survives an omitted model currency. A bare dollar sign needs an explicit USD marker in the same item. Numbers in multiline notes and quantities such as “paid for 2 coffees” cannot supply a missing price.
- All 175 backend tests passed. The 48 new A.5/A.6 checks improved from 17 to 48 passing on the same inputs. Qwen passed all six [application regression suites](docs/roadmap.md#expense-conversation-reliability--before-41), including 8/8 new turns. Raw A.2 scores stayed unchanged.

## A.5 · Shared expense validation

- Direct capture and chat now verify a single proposed price against the user's text and keep only explicit notes. A missing, ambiguous or mismatched price requires clarification. Short replies can complete or correct a pending draft without losing the original date or note.
- All 141 backend tests passed. Nine of the 14 new checks exposed failures in the previous version. The two-step routing and A.2 scorer are unchanged.

## A.2 · Nullable category experiment

- Added `--schema category-enum` to the direct benchmark with the archived prompt. Correct categories rose from 0/6 to 2/6 for Qwen and 3/6 to 5/6 for Llama. Exact scores stayed at 5/16 and 3/16 respectively, with both at 0/5 capture.
- [A.2 remains deferred](docs/roadmap.md#a2-nullable-category-experiment). Neither the working router nor the scorer changed.

## A.2 · Missing amount prompt experiment

- Added an opt-in prompt comparison and raw reply logging to the direct benchmark. An offline test checks that only the approved sentence changes in model requests.
- Both models stopped guessing the missing cab fare but still scored 0/5 on capture. Qwen moved from 5/16 to 6/16 exact while dropping all five stated capture prices. Llama stayed at 3/16. [A.2 remains deferred](docs/roadmap.md#a2-capture-experiment). The router and scoring rules are unchanged.

## A.2 · One-call schema benchmark

- Added a standalone benchmark for raw A.2 tool decisions. It uses the archived prototype prompt, keeps the 16 cases and model settings fixed, and compares the shared argument schema with a per-operation schema before any tool dispatch.
- Both models went from 0/5 to 5/5 on placing capture arguments in `records`. Exact results moved from 4/16 to 5/16 on `qwen2.5:3b` and from 2/16 to 3/16 on Llama 3 8B Lexi Q5_K_M. Both remained at 0/5 on exact capture, and both supplied an invented amount for a partial expense under the new schema.
- `qwen2.5:3b` remains sufficient for the current router, which passed 24/24 v2 turns, 20/20 A.3 turns and 6/6 A.4 turns. A.2 stays deferred pending better grounding of fields and follow-up intent. The per-operation schema is available in the benchmark only.

## A.4 · Expense chat candidate selection

- An ambiguous edit or deletion now accepts a displayed `#ID` as a follow-up in the same chat. The existing confirmation flow shows the selected row and applies the original change. A changed or missing candidate requires a fresh request.
- Passed 125 backend tests, Ruff, Svelte check and the frontend build. In headless Chrome, a duplicate-name edit and deletion changed only the rows selected and confirmed. List, total, comparison and the A.3 capture flow also passed.
- The fixed-clock A.4 evaluation passed 6/6 turns on `qwen2.5:3b` Q4_K_M (digest `357c53fb659c`, 2.2 GB loaded on GPU). The model-led turns took 1.16–1.56 s and short ID replies took at most 0.02 s.

## A.3 · Expense chat follow-ups

- Expense chat now captures shorthand such as “450 for cab yesterday,” keeps a draft across clarifications, and replaces the confirmation when the amount changes. Notes come from a separate note in the request. Short read refinements retain the previous date and currency filters.
- On `qwen2.5:3b` Q4_K_M (digest `357c53fb659c`, 2.2 GB loaded on GPU), the original conversation v2 eval passed 24/24 turns and the A.3 suite passed 20/20. Capture v1 passed 7/7 cases and conversation v1 passed 9/9 cases. Warm turns needing inference took about 0.6–2.5 s, while short amount replies ran without inference.
- Passed 116 backend tests, Ruff, Svelte check, and the frontend build. Headless Chrome verified shorthand capture, cancellation, a short amount reply, a corrected preview, and a single confirmed save with the original date. The existing Starlette/httpx deprecation warning remains.

## Expense conversation reliability · baseline

- Added a versioned evaluation for short replies, optional notes, corrections, query filters and confirmation effects. Each case runs against a disposable ledger with a fixed clock.
- On the original agent, `qwen2.5:3b` Q4_K_M (digest `357c53fb659c`, 1.9 GB on disk, 2.2 GB loaded on GPU) passed 14/24 turns and 3/8 scenarios. Warm model turns took 0.59–2.31 s. The original nine-case suite passed despite a preview copying the whole input into the description.
- Baseline backend suite passed 89 tests with the existing Starlette/httpx deprecation warning. Ruff lint and formatting passed for the evaluation runner.
- An early one-call prototype passed 9/24 turns and 1/8 scenarios on the same model. A typed revision failed both capture scenarios attempted before the run stopped. In headless Chrome, “Paid for the cab yesterday” returned a read-filter clarification. The typed revision passed 94 backend tests and failed the implicit-note regression. Ruff and frontend checks passed. The prototype is preserved separately for follow-up.

## Manual batch expenses

- Added manual entry of multiple expenses from the Expenses page, with per-row validation and a single transactional save.
- Tests were skipped at the user's request.

## Finance overview and income

- Added manual income CRUD and an investment expense category. Finance overview calculates income, spending, invested and remaining by currency, with cash-flow trends, spending breakdown and recent activity.
- Schema v4 migrates v3 expenses atomically and preserves issued-ID high water. Existing expense APIs remain available.
- Backend verification passed 89 tests and Ruff lint and formatting (55 files). The existing Starlette/httpx deprecation warning remains. Synthetic capture evaluation on `qwen2.5:3b` passed 44/44 checks and 7/7 cases.
- Svelte check passed with 0 errors and warnings and the production build passed. Final browser regression was not run. User visual and functional review is pending.
- Live deployment verified a stopped data-directory backup and its hash, schema v3 to v4, preserved expense count and the new incomes table. SQLite quick_check returned ok before and after. GET /health, /, /api/finance/overview and /api/incomes returned 200 on localhost.

## Dashboard UI polish

- Refined dark and light themes with cool graphite and periwinkle, matching favicon, shared button styles, clearer header actions, quieter table actions, active filter indication and cancel/apply controls. Metrics use tabular numbers.
- Svelte check passed with 0 errors and warnings, production build passed, and the live root returned HTTP 200.

## Dashboard theme refinement

- Default to a matte dark palette with a header toggle for light mode. Persist the choice in localStorage as `engram-theme`; charts and native controls follow the active theme.
- Svelte check passed with 0 errors and warnings; production build passed. Existing service refresh returned HTTP 200 for `/`.

## Dashboard UI.2–UI.5 · Svelte expense dashboard

- Replaced the static browser UI with Svelte, TypeScript, Vite and Chart.js. Added shared filters, currency metrics, charts, searchable paginated history, expense dialogs, chat confirmation and an independently loaded insights sidebar. FastAPI serves the compiled assets; Docker builds them in a pinned Bun stage.
- UI.2 and UI.3 passed independent frontend and backend gates (77 backend tests, Ruff lint and format). Synthetic Chrome checks covered chart rendering, filtering, pagination, scrolling and a 390px layout. The existing Starlette/httpx deprecation warning remains.
- UI.4–5 passed Svelte check with 0 errors and warnings and the production build (140 modules, 283.32 kB JS). Final user visual and functional review is pending. Additional interactive polish checks were waived; the Docker engine was unavailable for container verification.

## Dashboard UI.1.4 · Grounded expense insights

- Added `POST /api/expenses/insights`, which shares filtered analytics with the dashboard. Ollama selects evidence IDs for short, server-rendered currency-specific facts. Unavailable or invalid model responses return grounded fallback facts. Empty results bypass Ollama; raw expense names, descriptions and search text stay outside the model prompt.
- Independent verification passed 77 backend tests, Ruff lint, formatting (44 files), and `git diff --check`. The existing Starlette/httpx deprecation warning remains.
- The versioned synthetic insight eval independently passed 25/25 checks and 5/5 cases on local `qwen2.5:3b` Q4_K_M, digest `357c53fb659c`, 1.9 GB disk and 2.2 GB Ollama GPU allocation. Implementation cold request 7.94 s, independent warm requests 0.69–1.25 s and the empty case 0 s. GPU usage sampled at 922 MiB unloaded and 3,042 MiB loaded. This small dataset measures the synthetic selection baseline.
- Dashboard Phase 1 backend milestones are complete and verified.

## Dashboard UI.1.3 · Paginated expense history

- Added `GET /api/expenses/history` with shared period, Unicode search, category, currency and amount filters. The endpoint returns bounded pages, a matching count and an opaque continuation cursor. Keyset pagination uses the UTC expense timestamp and ID in either sort direction.
- Independent verification passed 67 backend tests, including dashboard count parity across pages, tied timestamps, pagination bounds and legacy name-only filtering. Ruff lint passed and all 39 files were already formatted. The existing Starlette/httpx deprecation warning remains.

## Dashboard UI.1.2 · Expense analytics

- Added `GET /api/expenses/dashboard` with currency-specific totals, counts, daily averages, largest expenses, category spending, zero-filled local calendar trends and comparable prior-period totals. Current and comparison rows come from one SQLite read snapshot; all-time averages use the full matching data span.
- Independent verification passed 62 backend tests, including a concurrent write during a read snapshot, boundary dates, mixed currencies, filters and empty results. Ruff lint passed and all 37 files were already formatted. The existing Starlette/httpx deprecation warning remains.

## Dashboard UI.1.1 · Shared expense filters

- Added a common filter contract for weekly, monthly, custom and all-time dashboard queries, with Kolkata date boundaries and matching prior-period comparisons. Unicode search matches expense names and descriptions through the shared repository query.
- Independent verification passed 57 backend tests, Ruff lint and formatting. Existing expense history and name-only filtering remain compatible. The existing Starlette TestClient deprecation warning remains.

## Phase 3 · Informal expense-history requests

- Recognize clear dated spending questions, including "what did i spent on , on 18th december", as read-only list or total operations. The date parser and its current-year rule remain intact.
- Independent verification passed 28 tests and Ruff checks. A seeded check returned only the requested date without writing records. The conversational model evaluation improved from 7/9 to 8/9 exact cases on the expanded dataset. The remaining create case and two capture cases also failed on the unchanged baseline.

## Phase 2–3 · Natural date usability fix

- Conversational capture and read filters now recognize ordinary English dates, unambiguous slash dates, and explicit date ranges. Clarification uses a readable date example when the date is missing or ambiguous.
- Independently verified the reported medicine request and equivalent numeric date against a disposable database. Both previewed INR 100 on 15 December 2026 and persisted the correct local date after confirmation. Ambiguous numeric dates left the database unchanged.
- Locked tests passed 27 cases. Ruff lint and formatting passed, and local model evaluations scored 44/44 capture checks and 26/26 conversation checks.

## Phase 3 · Conversational expense operations

- Added an in-process registry that validates tool arguments before dispatch and a two-stage Ollama router for expense lists, totals, comparisons, capture, corrections and deletion. Read results derive from the expense service and keep currencies separate. Browser and capture API writes share the validated create tool.
- Create, correction and deletion through conversation require explicit confirmation. Single-use tokens expire after five minutes; record mutations check the preview snapshot within a SQLite write transaction. Schema version 3 preserves existing expenses and prevents ID reuse.
- Independent verification found a date-filter edge case for ISO dates outside the 2000s. Explicit dates, inclusive ISO ranges, today and yesterday are now resolved deterministically, and unsupported temporal phrases request clarification. The locked suite passed 23 tests and Ruff lint and formatting. The local Qwen 2.5 3B evaluation passed 26/26 checks and 8/8 exact synthetic cases after splitting intent classification from argument extraction. Unsupported or uncertain requests may require clarification; these cases measure a limited baseline.
- Independent headless Chrome verification covered manual create, edit, filter and delete, natural-language batch preview and save, totals, comparisons, cancellation, stale-record rejection and replay rejection. A separate v2-to-v3 upgrade preserved the full synthetic row and allocated a new ID after deletion. The existing Starlette TestClient deprecation warning remains.

## Phase 2 · Natural-language expense capture

- Added structured Ollama extraction with configurable local model and endpoint, validation against the expense domain, fixed-clock relative dates, and clarification for unresolved fields. The browser previews one or multiple expenses for review before saving through one atomic expense-service transaction.
- Evaluated `qwen2.5:3b` (Q4_K_M) on six synthetic cases. Measured 37/37 field and status checks, 6/6 exact cases, 4.70 s cold and 1.25–1.97 s warm latency, 1.9 GB disk and 2.2 GB model GPU allocation. The initial installed 8B candidate performed poorly. See the codebase map for configuration and measured baseline.
- Implementation verification passed 15 backend tests, including failed-batch rollback, invalid inputs and Ollama errors, plus Ruff lint and formatting. Extraction currently supports ISO dates, today and yesterday. Every proposed expense remains subject to user review.

## Phase 1.1 · backend refactor

- Refactored expense handling into async class-based FastAPI controllers, services with transaction ownership, SQLAlchemy ORM repositories, and Pydantic inputs, outputs and statistics. Repositories return database models; services return DTOs. Existing SQLite migrations and the API and database formats remain compatible.
- Added typed repository write and filter models, private service calculation methods, shared expense domain values, specific errors with centralized HTTP responses, and a repository factory for injection. Standardized top-level imports and added Ruff formatting and lint checks.
- The locked backend suite passed 9 tests, including migration, persistence, Unicode filters, rollback after a flushed write, typed layer boundaries, injected repository use and error responses. Ruff lint and format checks passed. The existing Starlette TestClient deprecation warning remains.

## Phase 1 · expense refinement

- Added fixed categories and currencies, names, UTC timestamps, inclusive filters and currency-separated monthly insights. Version 1 data migrates with original categories retained. Locked tests, independent synthetic migration and boundary checks, and Chrome CRUD, filters and insights verification passed.

## Phase 0 baseline

Established repository guidance, the layer-first architecture, and the milestone roadmap.

## Phase 1 · complete

- Milestones 1.1–1.4: local API, SQLite expense persistence, correction/deletion, filtered history and totals. Pytest passed, including reopening and failed-write checks. Milestone 1.5 adds the browser UI; Chrome verified invalid input, create, reload, edit, filter, and delete. Phase 1 complete.

## Container baseline · D.1

- Added a Compose deployment with a host-mounted data directory, a configurable Python base version, and documented backup, restore and upgrade steps. Added a migration rollback test covering a failure after a row has been copied.
- Verification: pytest passed 10 tests (with the existing Starlette deprecation warning); Ruff lint and format checks passed. An isolated Docker Compose trial with Python 3.12 and an upgrade to 3.13.18 returned 200 for the frontend, static assets and health endpoint; a synthetic record survived restart and upgrade. Version 1 migration and failed migration rollback were verified in SQLite.
