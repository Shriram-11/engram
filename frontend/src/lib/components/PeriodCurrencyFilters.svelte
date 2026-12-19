<script lang="ts">
  import { currencies, type FinanceFilters } from "../api/client";

  let {
    filters,
    onChange,
    onReset,
  }: {
    filters: FinanceFilters;
    onChange: (filters: FinanceFilters) => void;
    onReset: () => void;
  } = $props();
  let open = $state(false);
  let draft = $state<FinanceFilters>({});
  let error = $state("");
  let filterButton: HTMLButtonElement;
  const panelId = $props.id();
  let active = $derived(
    filters.period === "custom" || Boolean(filters.currency),
  );

  function show() {
    draft = { ...filters, period: filters.period ?? "this_month" };
    error = "";
    open = true;
  }

  function close() {
    open = false;
    filterButton?.focus();
  }

  function choosePeriod(event: Event) {
    const select = event.currentTarget as HTMLSelectElement;
    const period = select.value as FinanceFilters["period"];
    if (period === "custom") {
      select.value = filters.period ?? "this_month";
      show();
      draft.period = "custom";
      return;
    }
    open = false;
    onChange({ ...filters, period, start: undefined, end: undefined });
  }

  function apply() {
    if (
      draft.period === "custom" &&
      (!draft.start || !draft.end || draft.end < draft.start)
    ) {
      error = "Choose a valid start and end date.";
      return;
    }
    onChange({
      ...draft,
      currency: draft.currency || undefined,
      start: draft.period === "custom" ? draft.start : undefined,
      end: draft.period === "custom" ? draft.end : undefined,
    });
    close();
  }

  function reset() {
    open = false;
    error = "";
    onReset();
  }
</script>

<svelte:window
  onkeydown={(event) => {
    if (open && event.key === "Escape") close();
  }}
/>
<div class="filter-wrap">
  <div class="controls">
    <label>
      <span class="sr-only">Period</span>
      <select value={filters.period ?? "this_month"} onchange={choosePeriod}>
        <option value="this_week">This week</option>
        <option value="last_week">Last week</option>
        <option value="this_month">This month</option>
        <option value="all_time">All time</option>
        <option value="custom">Custom dates</option>
      </select>
    </label>
    <button
      class:active
      bind:this={filterButton}
      aria-expanded={open}
      aria-controls={panelId}
      onclick={() => (open ? close() : show())}
      >Filters{filters.currency ? ` · ${filters.currency}` : ""}</button
    >
    {#if active || (filters.period && filters.period !== "this_month")}
      <button class="btn-ghost reset" onclick={reset}>Reset</button>
    {/if}
  </div>
  {#if open}
    <form
      class="panel"
      id={panelId}
      onsubmit={(event) => {
        event.preventDefault();
        apply();
      }}
    >
      <div class="panel-heading">
        <strong>Filters</strong>
        <button
          type="button"
          class="btn-ghost"
          aria-label="Close filters"
          onclick={close}>×</button
        >
      </div>
      <div class="fields">
        <label class="full"
          >Period
          <select bind:value={draft.period}>
            <option value="this_week">This week</option>
            <option value="last_week">Last week</option>
            <option value="this_month">This month</option>
            <option value="all_time">All time</option>
            <option value="custom">Custom dates</option>
          </select>
        </label>
        {#if draft.period === "custom"}
          <label>Start date<input type="date" bind:value={draft.start} /></label
          >
          <label>End date<input type="date" bind:value={draft.end} /></label>
        {/if}
        <label class="full"
          >Currency
          <select bind:value={draft.currency}>
            <option value={undefined}>All currencies</option>
            {#each currencies as currency}
              <option value={currency}>{currency}</option>
            {/each}
          </select>
        </label>
      </div>
      {#if error}<p role="alert">{error}</p>{/if}
      <div class="footer">
        <button type="button" class="btn-ghost" onclick={close}>Cancel</button>
        <button type="submit" class="btn-primary">Apply filters</button>
      </div>
    </form>
  {/if}
</div>

<style>
  .filter-wrap {
    position: relative;
  }
  .controls,
  .panel-heading,
  .footer {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .controls {
    flex-wrap: wrap;
  }
  select,
  input {
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 9px 10px;
    font: inherit;
    color: var(--text);
    background: var(--surface);
    min-width: 0;
  }
  button {
    white-space: nowrap;
  }
  .active {
    color: var(--accent);
    border-color: var(--accent);
  }
  .reset {
    padding-inline: 8px;
  }
  .panel {
    position: absolute;
    right: 0;
    top: calc(100% + 8px);
    z-index: 5;
    width: 340px;
    max-width: calc(100vw - 32px);
    padding: 16px;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    box-shadow: 0 8px 24px var(--shadow);
  }
  .panel-heading {
    justify-content: space-between;
    margin-bottom: 12px;
  }
  .panel-heading button {
    padding: 2px 8px;
    font-size: 20px;
    line-height: 1;
  }
  .fields {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .fields label {
    display: grid;
    gap: 6px;
    font-size: 13px;
    color: var(--muted);
    min-width: 0;
  }
  .fields select,
  .fields input {
    width: 100%;
  }
  .full {
    grid-column: 1 / -1;
  }
  .footer {
    justify-content: flex-end;
    margin-top: 16px;
  }
  p {
    color: var(--danger);
    font-size: 13px;
    margin-bottom: 0;
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  @media (max-width: 500px) {
    .panel {
      position: fixed;
      left: 16px;
      right: 16px;
      top: 20%;
      width: auto;
      max-width: none;
    }
  }
</style>
