<script lang="ts">
  import type { Expense } from "../../../lib/api/client";
  import { date, money } from "../../../lib/format";
  import SearchInput from "../../../lib/components/SearchInput.svelte";
  let {
    expenses,
    totalCount,
    search,
    order,
    loading,
    loadingMore,
    hasMore,
    error,
    onSearchChange,
    onOrderChange,
    onLoadMore,
    onRetry,
    onAdd,
    onAddMultiple,
    onEdit,
    onDelete,
  }: {
    expenses: Expense[];
    totalCount: number;
    search: string;
    order: "asc" | "desc";
    loading: boolean;
    loadingMore: boolean;
    hasMore: boolean;
    error: string;
    onSearchChange: (value: string) => void;
    onOrderChange: (value: "asc" | "desc") => void;
    onLoadMore: () => void;
    onRetry: () => void;
    onAdd?: () => void;
    onAddMultiple?: () => void;
    onEdit?: (row: Expense) => void;
    onDelete?: (row: Expense) => void;
  } = $props();
  function scroll(event: Event) {
    const el = event.currentTarget as HTMLElement;
    if (
      hasMore &&
      !loading &&
      !loadingMore &&
      !error &&
      el.scrollHeight - el.scrollTop - el.clientHeight < 80
    )
      onLoadMore();
  }
</script>

<section class="history" aria-labelledby="history-title">
  <div class="heading">
    <div>
      <h2 id="history-title">Expense history</h2>
      <p>{totalCount} matching {totalCount === 1 ? "expense" : "expenses"}</p>
    </div>
    <div class="controls">
      {#if onAdd}<button class="btn-primary" onclick={onAdd}
          >+ Add expense</button
        >{/if}
      {#if onAddMultiple}<button class="btn-ghost" onclick={onAddMultiple}
          >Add multiple expenses</button
        >{/if}
      <SearchInput value={search} onChange={onSearchChange} /><label
        ><span class="sr-only">Sort by date</span><select
          value={order}
          onchange={(e) =>
            onOrderChange(e.currentTarget.value as "asc" | "desc")}
          ><option value="desc">Newest first</option><option value="asc"
            >Oldest first</option
          ></select
        ></label
      >
    </div>
  </div>
  <!-- Keyboard focus lets users scroll this region without a pointer. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
  <div
    class="scroll"
    onscroll={scroll}
    tabindex="0"
    role="region"
    aria-labelledby="history-title"
  >
    <table>
      <thead
        ><tr
          ><th>Date</th><th>Expense</th><th>Category</th><th class="amount"
            >Amount</th
          >{#if onEdit || onDelete}<th class="actions">Actions</th>{/if}</tr
        ></thead
      ><tbody
        >{#each expenses as expense (expense.id)}<tr
            ><td>{date(expense.expense_date)}</td><td
              ><strong>{expense.name}</strong>{#if expense.description}<small
                  >{expense.description}</small
                >{/if}</td
            ><td class="category"
              >{expense.category}{#if expense.legacy_category}<small
                  >Originally: {expense.legacy_category}</small
                >{/if}</td
            ><td class="amount"
              >{money(expense.amount_minor, expense.currency)}</td
            >{#if onEdit || onDelete}<td class="actions"
                >{#if onEdit}<button
                    class="btn-ghost"
                    onclick={() => onEdit?.(expense)}
                    aria-label={`Edit ${expense.name}`}>Edit</button
                  >{/if}{#if onDelete}<button
                    class="btn-ghost delete-action"
                    onclick={() => onDelete?.(expense)}
                    aria-label={`Delete ${expense.name}`}>Delete</button
                  >{/if}</td
              >{/if}</tr
          >{/each}</tbody
      >
    </table>
    {#if loading}<p class="state" role="status">
        Loading expenses…
      </p>{:else if error}<div class="state" role="alert">
        {error} <button onclick={onRetry}>Retry</button>
      </div>{:else if expenses.length === 0}<p class="state">
        No expenses match these filters.
      </p>{/if}{#if hasMore && !loading && !error}<div class="state">
        <button disabled={loadingMore} onclick={onLoadMore}
          >{loadingMore ? "Loading…" : "Load more"}</button
        >
      </div>{/if}
  </div>
</section>

<style>
  .history {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 8px;
    min-width: 0;
    overflow: hidden;
  }
  .heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
    padding: 18px 20px;
  }
  h2 {
    margin: 0;
  }
  p {
    margin: 4px 0 0;
    font-size: 12px;
  }
  .controls {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }
  select {
    font: inherit;
    color: var(--text);
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--elevated);
    padding: 9px;
  }
  .scroll {
    max-height: 360px;
    overflow: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }
  th {
    position: sticky;
    top: 0;
    background: var(--elevated);
    color: var(--muted);
    text-align: left;
    font-size: 11px;
    z-index: 1;
  }
  th,
  td {
    padding: 11px 20px;
    border-top: 1px solid var(--line);
  }
  td:first-child {
    white-space: nowrap;
  }
  td:nth-child(2) {
    overflow-wrap: anywhere;
    max-width: 360px;
  }
  small {
    display: block;
    color: var(--muted);
    margin-top: 3px;
  }
  .category {
    text-transform: capitalize;
  }
  .amount {
    text-align: right;
    font-family: "Geist Mono Variable", monospace;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .actions {
    white-space: nowrap;
    text-align: right;
  }
  tbody tr:hover {
    background: var(--elevated);
  }
  .actions .delete-action {
    color: var(--danger);
  }
  .actions button {
    padding: 4px 7px;
    margin-left: 4px;
    font-size: 12px;
  }
  .state {
    padding: 20px;
    text-align: center;
    color: var(--muted);
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  @media (max-width: 650px) {
    .heading {
      align-items: stretch;
      flex-direction: column;
    }
    .controls {
      flex-wrap: wrap;
    }
    th,
    td {
      padding: 10px;
    }
    table {
      min-width: 480px;
    }
  }
</style>
