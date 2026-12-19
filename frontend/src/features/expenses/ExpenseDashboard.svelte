<script lang="ts">
  import { onMount } from "svelte";
  import {
    api,
    type Dashboard,
    type Expense,
    type Filters,
  } from "../../lib/api/client";
  import { date } from "../../lib/format";
  import DashboardOverview from "./components/DashboardOverview.svelte";
  import ExpenseFilters from "./components/ExpenseFilters.svelte";
  import ExpenseTable from "./components/ExpenseTable.svelte";
  let filters: Filters = $state({ period: "this_week" }),
    search = $state("");
  let order: "asc" | "desc" = $state("desc");
  let dashboard: Dashboard | null = $state(null),
    expenses: Expense[] = $state([]);
  let totalCount = $state(0),
    cursor: string | null = $state(null);
  let dashboardLoading = $state(true),
    historyLoading = $state(true),
    loadingMore = $state(false);
  let dashboardError = $state(""),
    historyError = $state("");
  let dashboardRequest: AbortController | undefined,
    historyRequest: AbortController | undefined;
  let debounce: ReturnType<typeof setTimeout> | undefined;
  async function loadDashboard() {
    dashboardRequest?.abort();
    const request = new AbortController();
    dashboardRequest = request;
    dashboardLoading = true;
    dashboardError = "";
    try {
      const result = await api.dashboard(filters, request.signal);
      if (dashboardRequest === request && !request.signal.aborted)
        dashboard = result;
    } catch (error) {
      if (dashboardRequest === request && !request.signal.aborted)
        dashboardError =
          error instanceof Error ? error.message : "Could not load overview";
    } finally {
      if (dashboardRequest === request) dashboardLoading = false;
    }
  }
  async function loadHistory(append = false) {
    if (append && (!cursor || loadingMore || historyLoading)) return;
    historyRequest?.abort();
    const request = new AbortController();
    historyRequest = request;
    const next = append ? cursor : undefined;
    historyLoading = !append;
    loadingMore = append;
    historyError = "";
    try {
      const result = await api.history(
        { ...filters, order, cursor: next ?? undefined },
        request.signal,
      );
      if (historyRequest !== request || request.signal.aborted) return;
      if (append) {
        const ids = new Set(expenses.map((e) => e.id));
        expenses = [
          ...expenses,
          ...result.expenses.filter((e) => !ids.has(e.id)),
        ];
      } else expenses = result.expenses;
      totalCount = result.total_count;
      cursor = result.next_cursor;
    } catch (error) {
      if (historyRequest === request && !request.signal.aborted)
        historyError =
          error instanceof Error ? error.message : "Could not load expenses";
    } finally {
      if (historyRequest === request) {
        historyLoading = false;
        loadingMore = false;
      }
    }
  }
  function applyFilters(next: Filters) {
    filters = { ...next };
    dashboard = null;
    expenses = [];
    totalCount = 0;
    cursor = null;
    void loadDashboard();
    void loadHistory();
  }
  function reset() {
    clearTimeout(debounce);
    search = "";
    applyFilters({ period: "this_week" });
  }
  function changeSearch(value: string) {
    search = value;
    clearTimeout(debounce);
    debounce = setTimeout(
      () => applyFilters({ ...filters, search: value || undefined }),
      250,
    );
  }
  function changeOrder(value: "asc" | "desc") {
    order = value;
    expenses = [];
    totalCount = 0;
    cursor = null;
    void loadHistory();
  }
  function selectCategory(category: string) {
    applyFilters({
      ...filters,
      category: filters.category === category ? undefined : category,
    });
  }
  onMount(() => {
    void loadDashboard();
    void loadHistory();
    return () => {
      clearTimeout(debounce);
      dashboardRequest?.abort();
      historyRequest?.abort();
    };
  });
</script>

<div class="overview-heading">
  <div>
    <h1>Overview</h1>
    {#if dashboard?.current_period.start && dashboard.current_period.end}<p>
        {date(dashboard.current_period.start)} – {date(
          dashboard.current_period.end,
        )}
      </p>{/if}
  </div>
  <ExpenseFilters {filters} onChange={applyFilters} onReset={reset} />
</div>
<DashboardOverview
  {dashboard}
  loading={dashboardLoading}
  error={dashboardError}
  onRetry={loadDashboard}
  onCategorySelect={selectCategory}
/>
<ExpenseTable
  {expenses}
  {totalCount}
  {search}
  {order}
  loading={historyLoading}
  {loadingMore}
  hasMore={cursor !== null}
  error={historyError}
  onSearchChange={changeSearch}
  onOrderChange={changeOrder}
  onLoadMore={() => loadHistory(true)}
  onRetry={() => loadHistory()}
/>

<style>
  .overview-heading {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 1rem;
    margin-bottom: 1rem;
  }
  h1 {
    margin: 0;
    font-size: 23px;
  }
  p {
    margin: 5px 0 0;
    color: var(--muted);
    font-size: 14px;
  }
</style>
