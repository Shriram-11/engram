<script lang="ts">
  import type { Dashboard } from "../../../lib/api/client";
  import { money } from "../../../lib/format";
  import MetricCard from "./MetricCard.svelte";
  import SpendingTrend from "./SpendingTrend.svelte";
  import CategoryBreakdown from "./CategoryBreakdown.svelte";
  let {
    dashboard,
    loading,
    error,
    onRetry,
    onCategorySelect,
  }: {
    dashboard: Dashboard | null;
    loading: boolean;
    error: string;
    onRetry: () => void;
    onCategorySelect: (category: string) => void;
  } = $props();
  let selected = $state("");
  let currencies = $derived(Object.keys(dashboard?.by_currency ?? {}));
  $effect(() => {
    if (currencies.length && !currencies.includes(selected))
      selected = currencies.includes("INR") ? "INR" : (currencies[0] ?? "");
  });
  let currency = $derived(selected || "INR");
  let stats = $derived(dashboard?.by_currency[selected]);
</script>

{#if loading}
  <p role="status">Loading dashboard…</p>
{:else if error}
  <div role="alert">
    {error}
    <button type="button" onclick={onRetry}>Retry</button>
  </div>
{:else}
  {#if currencies.length > 1}
    <div class="currency">
      <label for="dashboard-currency">Currency view</label><select
        id="dashboard-currency"
        bind:value={selected}
        >{#each currencies as currency}
          <option value={currency}>{currency} </option>
        {/each}
      </select>
    </div>
  {/if}
  <div class="metrics">
    <MetricCard
      label="Total spending"
      value={money(stats?.total_minor ?? 0, currency)}
      detail={stats?.delta_percent != null
        ? `${stats?.delta_percent > 0 ? "+" : ""}${stats?.delta_percent}% vs previous period`
        : stats?.previous_total_minor != null
          ? `Previous: ${money(stats.previous_total_minor, currency)}`
          : "No comparison"}
    />
    <MetricCard label="Transactions" value={String(stats?.count ?? 0)} />
    <MetricCard
      label="Average daily"
      value={stats?.average_daily_minor == null
        ? "—"
        : money(stats.average_daily_minor, currency)}
    />
    <MetricCard
      label="Largest expense"
      value={stats?.largest_expense
        ? money(stats.largest_expense.amount_minor, currency)
        : "—"}
      detail={stats?.largest_expense?.name ?? ""}
    />
  </div>
  <div class="charts">
    <SpendingTrend
      trend={stats?.trend ?? []}
      {currency}
      granularity={dashboard?.granularity ?? "day"}
    />
    <CategoryBreakdown
      categories={stats?.by_category ?? {}}
      total={stats?.total_minor ?? 0}
      {currency}
      onSelect={onCategorySelect}
    />
  </div>
{/if}

<style>
  .currency {
    display: flex;
    justify-content: flex-end;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
    color: var(--muted);
    font-size: 0.8rem;
  }
  .currency select {
    border: 1px solid var(--line);
    border-radius: 6px;
    background: var(--surface);
    padding: 5px;
  }
  .metrics {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
  }
  .charts {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    margin-top: 10px;
  }
  @media (max-width: 800px) {
    .metrics {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .charts {
      grid-template-columns: 1fr;
    }
  }
</style>
