<script lang="ts">
  import { untrack } from "svelte";
  import { api, type FinanceFilters, type Income } from "../../lib/api/client";
  import { date, money } from "../../lib/format";
  import PeriodCurrencyFilters from "../../lib/components/PeriodCurrencyFilters.svelte";
  import SearchInput from "../../lib/components/SearchInput.svelte";

  let {
    revision,
    onAdd,
    onEdit,
    onDelete,
  }: {
    revision: number;
    onAdd: () => void;
    onEdit: (income: Income) => void;
    onDelete: (income: Income) => void;
  } = $props();
  let filters = $state<FinanceFilters>({ period: "this_month" });
  let search = $state("");
  let order = $state<"asc" | "desc">("desc");
  let incomes = $state<Income[]>([]);
  let totalCount = $state(0);
  let loading = $state(true);
  let error = $state("");
  let request: AbortController | undefined;
  let debounce: ReturnType<typeof setTimeout> | undefined;

  async function load() {
    request?.abort();
    const current = new AbortController();
    request = current;
    loading = true;
    error = "";
    try {
      const result = await api.incomes(
        { ...filters, search: search.trim() || undefined, order },
        current.signal,
      );
      if (request !== current || current.signal.aborted) return;
      incomes = result.incomes;
      totalCount = result.total_count;
    } catch (e) {
      if (request === current && !current.signal.aborted)
        error = e instanceof Error ? e.message : "Could not load income.";
    } finally {
      if (request === current && !current.signal.aborted) loading = false;
    }
  }

  function refresh() {
    clearTimeout(debounce);
    incomes = [];
    totalCount = 0;
    void load();
  }

  function applyFilters(next: FinanceFilters) {
    filters = { ...next };
    refresh();
  }

  function reset() {
    search = "";
    applyFilters({ period: "this_month" });
  }

  function changeSearch(value: string) {
    search = value;
    clearTimeout(debounce);
    request?.abort();
    incomes = [];
    totalCount = 0;
    loading = true;
    error = "";
    debounce = setTimeout(() => void load(), 250);
  }

  $effect(() => {
    revision;
    untrack(refresh);
    return () => {
      clearTimeout(debounce);
      request?.abort();
    };
  });
</script>

<div class="page-heading">
  <div>
    <h1>Income</h1>
    <p>Track income from salary, freelance work, and other sources.</p>
  </div>
  <div class="heading-actions">
    <PeriodCurrencyFilters {filters} onChange={applyFilters} onReset={reset} />
    <button class="btn-primary" onclick={onAdd}>+ Add income</button>
  </div>
</div>

<section class="ledger" aria-labelledby="income-history-heading">
  <div class="ledger-header">
    <div>
      <h2 id="income-history-heading">Income history</h2>
      <p aria-live="polite">
        {loading
          ? "Loading…"
          : error
            ? "Unavailable"
            : `${totalCount} ${totalCount === 1 ? "entry" : "entries"}`}
      </p>
    </div>
    <div class="tools">
      <SearchInput
        value={search}
        onChange={changeSearch}
        placeholder="Search income"
      />
      <label class="sort"
        ><span class="sr-only">Sort by date</span>
        <select
          value={order}
          onchange={(event) => {
            order = event.currentTarget.value as typeof order;
            refresh();
          }}
        >
          <option value="desc">Newest first</option>
          <option value="asc">Oldest first</option>
        </select>
      </label>
    </div>
  </div>
  {#if error}
    <div class="state" role="alert">
      <p>{error}</p>
      <button class="btn-ghost" onclick={refresh}>Try again</button>
    </div>
  {:else if loading}
    <p class="state" role="status">Loading income entries…</p>
  {:else if incomes.length === 0}
    <div class="state">
      <p>No income matches your filters.</p>
      {#if search || filters.currency || filters.period !== "all_time"}
        <button
          class="btn-ghost"
          onclick={() => {
            search = "";
            applyFilters({ period: "all_time" });
          }}>View all income</button
        >
      {/if}
    </div>
  {:else}
    <div class="table-scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Source</th>
            <th scope="col">Date</th>
            <th scope="col">Description</th>
            <th class="amount" scope="col">Amount</th>
            <th class="actions" scope="col"
              ><span class="sr-only">Actions</span></th
            >
          </tr>
        </thead>
        <tbody>
          {#each incomes as income (income.id)}
            <tr>
              <td class="source">{income.source}</td>
              <td class="date">{date(income.income_date)}</td>
              <td class="description">{income.description || "—"}</td>
              <td class="amount"
                >{money(income.amount_minor, income.currency)}<small
                  >{income.currency}</small
                ></td
              >
              <td>
                <div class="row-actions">
                  <button
                    class="btn-ghost"
                    onclick={() => onEdit(income)}
                    aria-label={`Edit ${income.source}`}>Edit</button
                  >
                  <button
                    class="btn-ghost delete"
                    onclick={() => onDelete(income)}
                    aria-label={`Delete ${income.source}`}>Delete</button
                  >
                </div>
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}
</section>

<style>
  .page-heading,
  .heading-actions,
  .ledger-header,
  .tools,
  .row-actions {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .page-heading,
  .ledger-header {
    justify-content: space-between;
    flex-wrap: wrap;
  }
  .page-heading {
    margin-bottom: 24px;
  }
  .heading-actions,
  .tools {
    flex-wrap: wrap;
  }
  h1 {
    font-size: 26px;
  }
  h2 {
    margin: 0;
    font-size: 17px;
  }
  p {
    margin: 6px 0 0;
  }
  .ledger {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    min-width: 0;
  }
  .ledger-header {
    padding: 18px 20px;
    gap: 16px;
  }
  .ledger-header p {
    font-size: 12px;
  }
  select {
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 9px 10px;
    background: var(--elevated);
    color: var(--text);
    font: inherit;
  }
  .table-scroll {
    overflow: auto;
    max-height: min(66vh, 760px);
  }
  table {
    width: 100%;
    min-width: 670px;
    border-collapse: separate;
    border-spacing: 0;
    font-size: 14px;
    text-align: left;
  }
  th,
  td {
    padding: 13px 20px;
    border-top: 1px solid var(--line);
    vertical-align: middle;
  }
  th {
    color: var(--muted);
    background: var(--elevated);
    font-weight: 500;
    font-size: 12px;
    position: sticky;
    top: 0;
    z-index: 1;
  }
  td {
    line-height: 1.45;
  }
  tbody tr:hover {
    background: var(--elevated);
  }
  .source {
    font-weight: 600;
    min-width: 150px;
    max-width: 270px;
    overflow-wrap: anywhere;
  }
  .description {
    min-width: 160px;
    max-width: 420px;
    color: var(--muted);
    overflow-wrap: anywhere;
  }
  .date {
    white-space: nowrap;
    color: var(--muted);
  }
  .amount {
    text-align: right;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  td.amount {
    font-weight: 600;
  }
  small {
    display: block;
    color: var(--muted);
    font-size: 11px;
    font-weight: 400;
  }
  .actions {
    width: 120px;
  }
  .row-actions {
    justify-content: flex-end;
    gap: 3px;
  }
  .row-actions button {
    font-size: 12px;
    padding: 5px 7px;
  }
  .row-actions .delete:hover {
    color: var(--danger);
  }
  .state {
    padding: 40px 20px;
    text-align: center;
    border-top: 1px solid var(--line);
    margin: 0;
  }
  .state p {
    margin: 0 0 12px;
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  @media (max-width: 700px) {
    .heading-actions,
    .tools {
      width: 100%;
    }
    .ledger-header {
      padding: 14px;
    }
  }
</style>
