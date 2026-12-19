<script lang="ts">
  import {
    api,
    type FinanceCurrencyOverview,
    type FinanceFilters,
    type FinanceOverview,
  } from "../../lib/api/client";
  import { date } from "../../lib/format";
  import PeriodCurrencyFilters from "../../lib/components/PeriodCurrencyFilters.svelte";
  import FinanceMetricCards from "./components/FinanceMetricCards.svelte";
  import CashFlowChart from "./components/CashFlowChart.svelte";
  import SpendingBreakdown from "./components/SpendingBreakdown.svelte";
  import RecentTransactions from "./components/RecentTransactions.svelte";
  import IncomeAllocation from "./components/IncomeAllocation.svelte";
  let {
    revision,
    onAddExpense,
    onAddIncome,
    onNavigate,
  }: {
    revision: number;
    onAddExpense: () => void;
    onAddIncome: () => void;
    onNavigate: (page: "expenses" | "income") => void;
  } = $props();
  let filters = $state<FinanceFilters>({ period: "this_month" });
  let result = $state<FinanceOverview | null>(null);
  let selected = $state("");
  let loading = $state(true);
  let error = $state("");
  let retry = $state(0);
  let currencies = $derived(Object.keys(result?.by_currency ?? {}));
  let currency = $derived(
    currencies.includes(selected)
      ? selected
      : currencies.includes("INR")
        ? "INR"
        : (currencies[0] ?? filters.currency ?? "INR"),
  );
  const empty: FinanceCurrencyOverview = {
    income_minor: 0,
    spending_minor: 0,
    invested_minor: 0,
    remaining_minor: 0,
    spending_percent: null,
    invested_percent: null,
    remaining_percent: null,
    income_count: 0,
    expense_count: 0,
    by_category: {},
    trend: [],
    recent_activity: [],
  };
  let data = $derived(result?.by_currency[currency] ?? empty);
  $effect(() => {
    const currentFilters = filters;
    void revision;
    void retry;
    const controller = new AbortController();
    loading = true;
    error = "";
    result = null;
    api
      .financeOverview(currentFilters, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) result = value;
      })
      .catch((e: unknown) => {
        if (!controller.signal.aborted)
          error = e instanceof Error ? e.message : "Unable to load overview";
      })
      .finally(() => {
        if (!controller.signal.aborted) loading = false;
      });
    return () => controller.abort();
  });
</script>

<div class="overview">
  <header>
    <div>
      <h1>Finance overview</h1>
      <p>
        {result?.current_period.start && result.current_period.end
          ? `${date(result.current_period.start)} – ${date(result.current_period.end)}`
          : filters.period === "all_time"
            ? "All time"
            : "Selected period"}
      </p>
    </div>
    <PeriodCurrencyFilters
      {filters}
      onChange={(value) => (filters = value)}
      onReset={() => (filters = { period: "this_month" })}
    />
  </header>
  {#if loading}<p role="status">Loading overview…</p>{:else if error}<div
      role="alert"
    >
      {error} <button onclick={() => retry++}>Retry</button>
    </div>{:else}<div class="currency-row">
      {#if currencies.length > 1}<label
          >Currency <select
            value={currency}
            onchange={(event) => (selected = event.currentTarget.value)}
            >{#each currencies as item}<option value={item}>{item}</option
              >{/each}</select
          ></label
        >{:else if currencies.length}<span>Showing {currency}</span>{/if}
    </div>
    <FinanceMetricCards {data} {currency} />
    <div class="charts">
      <CashFlowChart
        {data}
        {currency}
        granularity={result?.granularity ?? "day"}
      /><SpendingBreakdown {data} {currency} />
    </div>
    <div class="bottom">
      <RecentTransactions
        activity={data.recent_activity}
        {currency}
        {onAddExpense}
        {onAddIncome}
        {onNavigate}
      /><IncomeAllocation {data} {currency} />
    </div>{/if}
</div>

<style>
  .overview {
    display: grid;
    gap: 16px;
  }
  header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
  }
  h1 {
    font-size: 1.8rem;
    margin: 0;
  }
  header p {
    margin: 5px 0 0;
    color: var(--muted);
  }
  .currency-row {
    color: var(--muted);
    font-size: 0.85rem;
  }
  .currency-row:empty {
    display: none;
  }
  select {
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 5px;
  }
  .charts {
    display: grid;
    grid-template-columns: 1.4fr 1fr;
    gap: 14px;
  }
  .bottom {
    display: grid;
    grid-template-columns: 2fr 0.9fr;
    gap: 14px;
  }
  @media (max-width: 900px) {
    .charts,
    .bottom {
      grid-template-columns: 1fr;
    }
  }
  @media (max-width: 650px) {
    header {
      flex-direction: column;
    }
  }
</style>
