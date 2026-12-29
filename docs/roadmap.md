# Development roadmap

The milestones preserve the proposal’s order of capabilities, with repository design added at the start. Each milestone names one reviewable outcome and an observable completion check. Use the milestones as commit or PR boundaries as their scope warrants.

## Phase 0 · Repository foundation

| Milestone | Outcome | Completion check |
|---|---|---|
| 0.1 | Project root and navigation | Repository contains the README, ignore rules, roadmap, architecture notes, and agent instructions. |
| 0.2 | Module and dependency boundaries | Trace one expense write and identify where a second module would be registered. |
| 0.3 | Learning and verification workflow | Review the agent instructions and identify how to start and verify 1.1. |

See [Phase 0](phase-0.md) for the directory tree and setup details.

## Phase 1 · Manual expense tracking

| Milestone | Outcome | Completion check |
|---|---|---|
| 1.1 | `backend/` package, FastAPI startup, and Pytest | Start the local API, load settings at startup, and pass a health endpoint test. Document both commands. |
| 1.2 | First expense write and read | Exercise the expense controller, service, domain model, and repository against a migrated temporary SQLite database. Verify data survives reopening and invalid input leaves it untouched. |
| 1.3 | Correction and deletion | Update and delete by record ID, with tests for invalid changes and missing records. |
| 1.4 | History, date filters, and totals | A fixed dataset produces the expected list and monthly or category totals, including empty results and date boundaries. |
| 1.5 | Manual web interface in `frontend/` | Use its HTTP client to complete a create, browse, filter, edit, and delete flow from the browser, and see a readable validation error. |

## Phase 2 · Natural-language expense capture

| Milestone | Outcome | Completion check |
|---|---|---|
| 2.1 | Ollama client and evaluation baseline | Run a local inference with Ollama and one candidate model. Record the model, quantization, latency, memory, and storage. Commit a small input-and-expected-output dataset with synthetic examples. |
| 2.2 | Extract one expense as structured data | Score expected fields on the evaluation cases and reject malformed outputs. Resolve relative dates with a fixed clock and configured timezone. |
| 2.3 | Preview and save one expense | Show the validated fields, ask for missing or ambiguous details, and save through the expense service. Verify persisted values and failed-write cases. |
| 2.4 | Support multiple expenses in one message | Extract and display both records in the groceries-and-transport example. Verify that clarification and a failed batch leave the database unchanged. |

## Phase 3 · Conversational expense operations

| Milestone | Outcome | Completion check |
|---|---|---|
| 3.1 | In-process tool registry and validated dispatcher | Dispatch a known tool through its handler and reject unknown tools or invalid arguments before execution. |
| 3.2 | Read intents and expense queries | Route list, total, and comparison requests. Check selected tools, arguments, and answers against seeded totals. |
| 3.3 | Route create requests through the same dispatcher | Existing capture examples reach the validated write operation and return the persisted records. |
| 3.4 | Conversational correction and deletion | Resolve a unique record, clarify ambiguous matches, and verify confirmation applies to the intended destructive operation. Cover unsupported requests in the evaluation suite. |

## Dashboard overhaul · before Phase 4

[The expense dashboard overhaul](dashboard-overhaul.md) has completed backend and frontend implementation (UI.1.1 through UI.5). Final user visual and functional review is pending. Additional interactive polish checks were waived; the Docker engine was unavailable for the new frontend container build and run. Review the dashboard before expanding into additional modules.

## Finance overview · extension delivered

Overview, Expenses and Income navigation, manual income CRUD, investment categorization and currency-separated allocation analytics are implemented. Overview defaults to this month and Expenses to this week. User visual and functional review remains pending. Ideas and Notes remain future milestones.

See the [finance concept reference](../plans/finance-overview-concept.png) and [design notes](../plans/finance-overview-concept.md).

## Phase 4 · Ideas, notes, and multiple modules

### Expense conversation reliability · before 4.1

Improve expense chat with the current router and local model. Carry a draft and query filters into follow-ups. Application services continue to validate arguments, resolve dates and targets, and apply confirmed writes.

| Milestone | Outcome | Completion check |
|---|---|---|
| A.1 | Measure the current agent | Run the same model on one-turn and multi-turn cases with a fixed clock and disposable ledger. Record failures by turn, incorrect fields, writes and latency. |
| A.2 | Select typed tools · deferred | On the dedicated one-call benchmark, pass at least 15/16 cases overall and all five capture cases, with zero invented amounts or IDs. Verify that malformed actions reach no handler before enabling the path. |
| A.3 | Continue a conversation · verified | With the current router, capture a straightforward expense with a blank note unless the user supplies one. Answer a clarification, correct a preview, and refine a previous query. Verify that chats stay separate and only the current confirmed preview can write. |
| A.4 | Extend conversation handling across expense operations · verified | Continue ambiguous edits and deletes with a short reply selecting a displayed expense ID, then confirm the exact row. Recheck list, total, comparison, create, edit and delete, and verify the complete flow in the browser. |
| A.5 | Shared single-expense validation · verified | Check the proposed price against user text in capture previews and chat. Preserve an explicit note and accept a short amount correction without reusing an old token. |
| A.6 | Batch integrity · verified | Check each item and price against its own part of the request. Clarify incomplete or mismatched batches before confirmation and save complete batches atomically. |

**A.5 evidence.** Five of 14 deterministic tests passed on `6b0c024`. All 14 passed after sharing price and note validation. The old direct preview could accept an invented fare, an invoice number from a note, or a date component. It now asks for clarification and returns no records in those cases. A draft keeps the latest amount reply separately so a correction replaces the original price while retaining the date and note. These are application checks, separate from the raw A.2 scores.

**A.5 and A.6 verification on 2026-12-29.** Across both milestones, the same 48 new tests passed 17/48 on `6b0c024` and 48/48 after the changes. All 175 backend tests passed. Supplying deliberately incorrect extractions exposed failures that a live model did not reliably produce. The eight new live turns already passed on the old version and still passed after validation changed.

- Each proposed batch item must match the corresponding source text in order. This caught an omitted bus fare, swapped prices, duplicated rows and currency or date conflicts. The correct groceries and bus preview left the disposable ledger empty until confirmation, then saved 30,000 and 8,000 minor units together. Replaced and replayed tokens failed.
- A recognized batch with an ambiguous note, unsupported split or missing item asks for clarification without retaining a partial draft. The parser handles common English separators and conservatively checks title words. Reordered items and paraphrased titles may need restating. Manual entry and the structured save API retain their existing validation.
- On the unchanged two-step router, `qwen2.5:3b` (Q4_K_M, `357c53fb659c`, temperature 0, context 4,096, 2.16 GB GPU allocation) passed capture v1 7/7, conversation v1 9/9, v2 24/24 turns, A.3 20/20, A.4 6/6 and [A.5/A.6](../backend/eval/conversation-a5-a6.json) 8/8. The four new model-led turns took 1.48–2.12 seconds. The remaining replies and confirmations took at most 0.02 seconds.
- The direct A.2 rerun with the archived prompt and discriminated schema stayed at 5/16 exact for Qwen and 3/16 for Llama, both 0/5 capture. It stops before application validation. A.2 remains deferred.

A.1, A.3 and A.4 are complete. Keep `qwen2.5:3b` as the default for the current router. It passed 24/24 v2 turns, 20/20 A.3 turns and 6/6 A.4 turns using separate routing and extraction calls. A.4 verifies that a short candidate-selection reply resolves only an ID shown in the current chat and produces a new confirmation before any write.

The A.2 prototype at `b77da29` on `codex/conversation-agent-prototype` is the baseline for the 16-case raw-decision benchmark. The per-operation schema moved capture fields into `records` in all five capture cases for both models. Exact scores rose from 4/16 to 5/16 with Qwen 2.5 3B and from 2/16 to 3/16 with Llama 3 8B Lexi. Both scored 0/5 on exact capture. A model upgrade is unnecessary for the current router, and the larger model did not improve this A.2 benchmark.

#### A.2 capture experiment

**Diagnosis.** Tool accuracy held at 15/16 for Qwen and 14/16 for Llama across both schemas. The discriminated schema fixed the placement of `records` (0/5 → 5/5 for each model), yet every capture still had at least one error. On “Paid for the cab yesterday” Qwen supplied 50 and Llama 100. The archived prompt already prohibits guessing and `DraftExpense.amount` accepts null. A plausible decimal string still satisfies that type. The prompt leaves the model to decide whether to keep a partial record or switch to `clarify`.

[Ollama's structured output guide](https://docs.ollama.com/capabilities/structured-outputs) describes schema enforcement. [LLMStructBench](https://arxiv.org/abs/2602.14743) measures JSON validity separately from extraction accuracy. Engram's own results motivate testing whether a specific instruction helps the model leave an absent amount unset.

**Decision after the experiment.** Keep A.2 deferred and the two-step router unchanged. Both models stopped inventing the missing cab price. Neither asked for it, and Qwen lost every explicitly stated capture amount.

The [direct benchmark](../backend/eval/run_a2_tool_selection.py) used the hash-checked `b77da29` source and `--schema discriminated --show-raw` in both runs. The control used `--prompt archived`. The only request change with `--prompt missing-amount` was this sentence appended to the first system message after `prompt_for` for every case.

> For a new purchase with no stated price, keep the supplied details in a create record, set amount to null and ask how much it cost in clarification.

**Results on 2026-12-29.** Each model saw the same 16 cases once per prompt, in order, with identical histories and draft state, the clock fixed to 2026-12-18 in Asia/Kolkata and temperature 0. Ollama 0.40.26 used a 4,096-token context. The examples below were excluded. Replaying all 64 first replies with the original `9ce5ab8` scorer reproduced the recorded results. No repairs, draft merges, dispatches or ledger access occurred.

| Model and prompt | Schema /16 | Tool /16 | Fields /16 | Exact /16 | Capture /5 | Flagged amounts | Flagged IDs | Total time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen archived | 16 | 15 | 5 | 5 | 0 | 1 | 0 | 19.32 s |
| Qwen missing-amount | 16 | 14 | 6 | 6 | 0 | 0 | 0 | 19.18 s |
| Llama archived | 16 | 14 | 3 | 3 | 0 | 3 | 2 | 36.24 s |
| Llama missing-amount | 16 | 14 | 3 | 3 | 0 | 2 | 1 | 29.25 s |

Ollama reported 2.16 GB of GPU memory for `qwen2.5:3b` (Q4_K_M, `357c53fb659c`) and 6.02 GB for `taozhiyuai/llama-3-8b-lexi-uncensored:q5_k_m` (Q5_K_M, `83d8dd5e9b1c`). Times include model loading. One run per arm cannot establish a speed improvement.

- **Partial cab.** Both switched from an invented amount to JSON null, kept the name, added INR and copied the purchase into the note. Both returned `2026-12-17` instead of `yesterday`. Qwen left the category empty. Llama kept transport.
- **Stated prices.** Qwen went from five of five supplied prices to zero across four prompts, including both items of the batch. Llama retained four of five in both runs, omitting the bus record each time. These diagnostics do not affect exact scores.
- **Other cases.** Qwen gained `read_list` and `read_total` but routed a poem request to `create`. Llama gained `delete_name` and lost `edit_id`. Its two flagged amounts were a nested JSON string in the edit and the string `"null"` on the poem. It invented ID 1 for the ambiguous mutation. Both models still chose `new` on the amount follow-up and `edit` on the ambiguous request.

#### A.2 nullable category experiment

**2026-12-29 · A.2 remains deferred.** Restricting draft categories to Engram's 12 labels eliminated unsupported category names in the capture cases. Neither model gained or lost an exact pass. Both still invented a missing fare.

With `--prompt archived --show-raw`, compare `--schema discriminated` against `--schema category-enum`. Only the non-null branch of `DraftExpense.category` in the schema sent to Ollama changed, from a string to a reference to the existing `Category` enum. Omission and null remained allowed. The two runs used the same 16 cases, archived messages, models, digests, clock, temperature and GPU allocations as above. Replaying all 64 raw replies through the original `9ce5ab8` discriminated validator and scorer reproduced each result.

| Model | Correct categories /6 | Stated prices kept /5 | Schema /16 | Tool /16 | Fields /16 | Exact /16 | Capture /5 | Invented amounts / IDs | Time including load |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen control | 0 | 5 | 16 | 15 | 5 | 5 | 0 | 1 / 0 | 16.17 s |
| Qwen enum | 2 | 5 | 16 | 15 | 5 | 5 | 0 | 1 / 0 | 18.68 s |
| Llama control | 3 | 4 | 16 | 14 | 3 | 3 | 0 | 3 / 2 | 31.07 s |
| Llama enum | 5 | 4 | 16 | 14 | 3 | 3 | 0 | 3 / 2 | 31.21 s |

Category and price counts are diagnostics only. Five captures contain six expected records, including two in the batch. Category matches use the existing case-insensitive comparison and aliases. A missing record contributes no match.

- Qwen correctly categorized the partial cab and the bus. It assigned `shopping` to groceries, left three categories null and invented ₹50 for the partial cab.
- Llama changed both lunch categories from `Food` to `dining`. It still omitted the bus and invented ₹100 for the partial cab.
- Qwen preserved the original date phrase on one of six expected records and Llama on none, unchanged across runs. A useful next experiment would vary only the instruction to copy the original date expression. Keep checking for invented prices and missing rows independently.

Keep the gate at **at least 15/16 exact, 5/5 exact capture and zero invented amounts or IDs**. Any new path must reuse the A.5/A.6 validation and prove that malformed or ambiguous actions reach no handler.

**Expected raw decisions**

`450 for cab yesterday` supplies a price without specifying a currency.

```json
{
  "operation": "create",
  "arguments": {
    "draft_action": "new",
    "records": [
      {"name": "cab", "amount": "450", "category": "transport", "currency": null, "description": null, "date_expression": "yesterday"}
    ]
  },
  "clarification": null
}
```

`Paid for the cab yesterday` starts a draft that can accept an amount on the next turn.

```json
{
  "operation": "create",
  "arguments": {
    "draft_action": "new",
    "records": [
      {"name": "cab", "amount": null, "category": "transport", "currency": null, "description": null, "date_expression": "yesterday"}
    ]
  },
  "clarification": "How much was the cab?"
}
```

**Responsibilities beyond this experiment**

| Failure | Prompt or schema | Deterministic checks before acting |
|---|---|---|
| Missing or invented price | Preserve the partial purchase. Use a nullable decimal string. | Match amounts to price evidence for each item, excluding dates and IDs. Keep unsupported amounts unset and ask. |
| Extra notes, currency or category | Copy only an explicit note. Leave unstated currency null. Constrain category and currency to nullable Engram enums in a separate test. | Check the note against the user's note text and validate allowed values. Apply defaults only during preview. |
| Changed date or broader read | Copy the original capture phrase. For a single-day read return equal bounds. | Resolve source dates with the application clock. Preserve filters on refinements and clarify uncertain scope. |
| Draft replaced by a short reply | Use `update` for an answer to the pending amount question. | Bind the reply to the current chat's waiting draft. Preserve prior fields and clarify conflicts before replacing anything. |
| Ambiguous mutation or invented ID | Choose `clarify` for competing actions. Supply only explicit targets. | Block ambiguous actions. Check IDs against the request or displayed candidates, require a unique match and confirm the exact change before writing. |

Local reference: `../local-agent/app/chat.py` demonstrates assembling recent messages for the model. Engram also needs structured draft and tool state for ledger operations.

### Module milestones

| Milestone | Outcome | Completion check |
|---|---|---|
| 4.1 | Ideas module | Capture an idea, edit its title, tags, category, and status, and retrieve it through the shared conversation entry point. |
| 4.2 | Notes module | Capture a note with a topic, then retrieve and correct it using note-specific validation and tools. |
| 4.3 | Mixed-module requests | Evaluate requests with expense, idea, and note intents. Confirm module selection and report each operation’s outcome accurately, including partial success. |

## Phase 5 · Search and semantic retrieval

| Milestone | Outcome | Completion check |
|---|---|---|
| 5.1 | Keyword and metadata search | Use SQLite FTS5 to retrieve notes and ideas by text and filters such as topic, date, and module. Build a labeled relevance dataset. |
| 5.2 | Local embeddings and similarity search | When needed, evaluate a SQLite vector extension (Vec1 is a candidate) and store embeddings and indexes in the same database. An evaluation query retrieves relevant records that use different wording; record latency and storage against the keyword baseline. |
| 5.3 | Index lifecycle | Create, update, and delete source records and verify index behavior. Rebuild the derived index from primary records. |
| 5.4 | Hybrid search | Combine keyword and vector results and measure retrieval relevance against both baselines using the same cases. |

## Phase 6 · Grounded answers and synthesis

| Milestone | Outcome | Completion check |
|---|---|---|
| 6.1 | Answers from retrieved records | Generate an answer to a single-topic question with references that resolve to stored records. |
| 6.2 | Summaries across multiple records and modules | Synthesize relevant notes and ideas, preserve provenance, and distinguish source facts from generated interpretations. |
| 6.3 | Insufficient or conflicting evidence | Evaluate answer faithfulness and reference accuracy, including empty retrieval and contradictory records. |

## Phase 7 · Persistent personal context

| Milestone | Outcome | Completion check |
|---|---|---|
| 7.1 | Explicit memories and user controls | Save, list, correct, and delete a preference, goal, or decision with a timestamp and provenance. Verify persistence across sessions. |
| 7.2 | Context selection | An evaluation case retrieves a relevant preference and leaves unrelated memories out of the prompt. |
| 7.3 | Conflicts and memory suggestions | Surface contradictory or outdated memories and verify that suggested memories are saved only after user approval. |

## Phase 8 · Bounded multi-step workflows

| Milestone | Outcome | Completion check |
|---|---|---|
| 8.1 | One traceable read-only workflow | A single agent retrieves ideas and learning goals, compares them, and returns a recommendation with references. The user can inspect the recorded steps. |
| 8.2 | Workflow state and failure handling | Verify step limits, retry behavior, and recovery from a failed retrieval. Exercise clarification during execution. |
| 8.3 | Approval checkpoints | Pause before an operation requiring approval. Test rejection, approval, and repeated execution for unintended state changes. |

## Phase 9 · Daily-use reliability

| Milestone | Outcome | Completion check |
|---|---|---|
| 9.1 | Export, import, and restore | Round-trip a fixture through export and import. Restore a backup to a fresh instance and compare records. |
| 9.2 | Conversation and model settings | Reopen a conversation and switch the configured local model. Verify useful feedback when a model is unavailable. |
| 9.3 | Resource and performance tuning | Measure representative latency, VRAM, and disk usage on the target RTX 4060 with 8 GB VRAM. Validate cleanup and any caching changes against that baseline. |
| 9.4 | Reproducible local installation and regression checks | Set up a clean instance, run smoke and AI regression checks, and review privacy and security. Introduce Docker Compose if it improves the supported installation path. |

## Milestone closeout

Record the behavior delivered, the verification results, learning takeaways, design decisions, and known limitations. For model-facing milestones also capture configuration, evaluation results, and measured resource usage. On completion of each phase, record what is ready for the next phase.

## Local deployment · container baseline

| Milestone | Outcome | Completion check |
|---|---|---|
| D.1 | Docker Compose installation with host-mounted SQLite data and configurable Python version | Rebuild and restart with the same data, exercise an upgrade using a backup, and verify failed migration rollback. |
