<script lang="ts">
  import {
    categories,
    currencies,
    type Filters,
  } from "../../../lib/api/client";
  let {
    filters,
    onChange,
    onReset,
  }: {
    filters: Filters;
    onChange: (filters: Filters) => void;
    onReset: () => void;
  } = $props();
  let open = $state(false);
  let draft = $state<Filters>({});
  let error = $state("");
  let filterButton: HTMLButtonElement;
  let count = $derived(
    [
      filters.category,
      filters.currency,
      filters.min_amount,
      filters.max_amount,
    ].filter(Boolean).length,
  );
  function show() {
    draft = { ...filters, period: filters.period ?? "this_week" };
    error = "";
    open = true;
  }
  function selectPeriod(event: Event) {
    const period = (event.currentTarget as HTMLSelectElement)
      .value as Filters["period"];
    if (period === "custom") {
      (event.currentTarget as HTMLSelectElement).value =
        filters.period ?? "this_week";
      show();
      draft.period = "custom";
      return;
    }
    onChange({ ...filters, period, start: undefined, end: undefined });
  }
  function apply() {
    if (
      draft.period === "custom" &&
      (!draft.start || !draft.end || draft.start > draft.end)
    ) {
      error = "Choose a valid start and end date.";
      return;
    }
    const min = draft.min_amount?.trim();
    const max = draft.max_amount?.trim();
    const valid = (value: string | undefined) =>
      !value ||
      (/^\d+(\.\d{1,2})?$/.test(value) && Number(value) <= 1_000_000_000);
    if (
      !valid(min) ||
      !valid(max) ||
      (min && max && Number(min) > Number(max))
    ) {
      error = "Enter a valid amount range with up to two decimal places.";
      return;
    }
    onChange({
      ...draft,
      category: draft.category || undefined,
      currency: draft.currency || undefined,
      min_amount: min || undefined,
      max_amount: max || undefined,
      search: filters.search,
      start: draft.period === "custom" ? draft.start : undefined,
      end: draft.period === "custom" ? draft.end : undefined,
    });
    open = false;
  }
  function reset() {
    open = false;
    error = "";
    onReset();
  }
</script>

<svelte:window
  onkeydown={(event) => {
    if (open && event.key === "Escape") {
      open = false;
      filterButton?.focus();
    }
  }}
/>
<div class="filter-wrap">
  <div class="controls">
    <label
      ><span class="sr-only">Period</span><select
        value={filters.period ?? "this_week"}
        onchange={selectPeriod}
        ><option value="this_week">This week</option><option value="last_week"
          >Last week</option
        ><option value="this_month">This month</option><option value="all_time"
          >All time</option
        ><option value="custom">Custom dates</option></select
      ></label
    ><button
      class:active={count > 0}
      bind:this={filterButton}
      aria-expanded={open}
      aria-controls="expense-filter-panel"
      onclick={() => (open ? (open = false) : show())}
      >Filters{count ? ` (${count})` : ""}</button
    >{#if count || (filters.period && filters.period !== "this_week") || filters.search}<button
        class="reset btn-ghost"
        onclick={reset}>Reset</button
      >{/if}
  </div>
  {#if open}<form
      class="panel"
      id="expense-filter-panel"
      onsubmit={(event) => {
        event.preventDefault();
        apply();
      }}
    >
      <div class="panel-heading">
        <strong>Filter expenses</strong><button
          type="button"
          class="btn-ghost"
          aria-label="Close filters"
          onclick={() => (open = false)}>×</button
        >
      </div>
      <div class="fields">
        <label
          >Period<select bind:value={draft.period}
            ><option value="this_week">This week</option><option
              value="last_week">Last week</option
            ><option value="this_month">This month</option><option
              value="all_time">All time</option
            ><option value="custom">Custom dates</option></select
          ></label
        >
        {#if draft.period === "custom"}<label
            >Start date<input type="date" bind:value={draft.start} /></label
          ><label>End date<input type="date" bind:value={draft.end} /></label
          >{/if}
        <label
          >Category<select bind:value={draft.category}
            ><option value="">All categories</option
            >{#each categories as category}<option value={category}
                >{category}</option
              >{/each}</select
          ></label
        >
        <label
          >Currency<select bind:value={draft.currency}
            ><option value="">All currencies</option
            >{#each currencies as currency}<option value={currency}
                >{currency}</option
              >{/each}</select
          ></label
        >
        <label
          >Minimum amount<input
            type="text"
            inputmode="decimal"
            bind:value={draft.min_amount}
          /></label
        ><label
          >Maximum amount<input
            type="text"
            inputmode="decimal"
            bind:value={draft.max_amount}
          /></label
        >
      </div>
      {#if error}<p role="alert">{error}</p>{/if}
      <div class="footer">
        <button
          class="btn-ghost"
          type="button"
          onclick={() => {
            open = false;
            filterButton?.focus();
          }}>Cancel</button
        ><button class="apply btn-primary" type="submit">Apply filters</button>
      </div>
    </form>{/if}
</div>

<style>
  .filter-wrap {
    position: relative;
  }
  .controls,
  .footer,
  .panel-heading {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .active {
    border-color: var(--accent);
    color: var(--accent);
  }
  .reset {
    border: 0;
    color: var(--muted);
  }
  select,
  input {
    font: inherit;
    color: var(--text);
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--elevated);
    padding: 9px;
    min-width: 0;
  }
  button {
    white-space: nowrap;
  }
  .panel {
    position: absolute;
    right: 0;
    top: calc(100% + 8px);
    width: 360px;
    max-width: calc(100vw - 32px);
    z-index: 5;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 8px;
    padding: 16px;
    box-shadow: 0 8px 24px var(--shadow);
  }
  .panel-heading {
    justify-content: space-between;
    margin-bottom: 14px;
  }
  .panel-heading button {
    padding: 2px 8px;
  }
  .fields {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }
  .fields label {
    display: grid;
    gap: 5px;
    font-size: 12px;
    color: var(--muted);
  }
  .fields select,
  .fields input {
    width: 100%;
  }
  .footer {
    justify-content: flex-end;
    margin-top: 16px;
  }
  .apply {
    background: var(--accent);
    color: var(--accent-foreground);
    border-color: var(--accent);
  }
  p {
    color: var(--danger);
    font-size: 13px;
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  @media (max-width: 500px) {
    .filter-wrap {
      width: 100%;
    }
    .controls {
      flex-wrap: wrap;
    }
    .panel {
      position: fixed;
      left: 16px;
      right: 16px;
      top: 20%;
      width: auto;
      max-width: none;
    }
    .fields {
      grid-template-columns: 1fr 1fr;
    }
  }
</style>
