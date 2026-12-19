<script lang="ts">
  import { onMount } from "svelte";
  import { Chart, registerables } from "chart.js";
  import { api, type Dashboard } from "../../lib/api/client";
  import { money, date } from "../../lib/format";
  Chart.register(...registerables);
  let dashboard: Dashboard | undefined = $state();
  let error = $state("");
  let canvas: HTMLCanvasElement;
  onMount(() => {
    let chart: Chart | undefined;
    let active = true;
    api
      .dashboard()
      .then((data) => {
        if (!active) return;
        dashboard = data;
        const first = Object.entries(data.by_currency)[0];
        if (first && canvas)
          chart = new Chart(canvas, {
            type: "bar",
            data: {
              labels: first[1].trend.map((x) => date(x.date)),
              datasets: [
                {
                  label: first[0],
                  data: first[1].trend.map((x) => x.total_minor / 100),
                  backgroundColor: "#3b8277",
                  borderRadius: 4,
                },
              ],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              plugins: { legend: { display: false } },
              scales: { y: { beginAtZero: true } },
            },
          });
      })
      .catch((e) => {
        if (active)
          error = e instanceof Error ? e.message : "Could not load dashboard";
      });
    return () => {
      active = false;
      chart?.destroy();
    };
  });
</script>

<div class="heading">
  <div>
    <h1>Expenses</h1>
    <p>This week</p>
  </div>
</div>
{#if error}<p role="alert" class="panel">
    Could not load expenses. {error}
  </p>{:else if !dashboard}<p role="status">
    Loading expenses…
  </p>{:else if !Object.keys(dashboard.by_currency).length}<div class="panel">
    <h2>No expenses this week</h2>
    <p>Your spending will appear here when expenses are recorded.</p>
  </div>{:else}<div class="metrics">
    {#each Object.entries(dashboard.by_currency) as [currency, stats]}<section
        class="panel"
      >
        <span>Total spending · {currency}</span><strong
          >{money(stats.total_minor, currency)}</strong
        >
      </section>
      <section class="panel">
        <span>Transactions · {currency}</span><strong>{stats.count}</strong>
      </section>
      <section class="panel">
        <span>Daily average · {currency}</span><strong
          >{stats.average_daily_minor === null
            ? "—"
            : money(stats.average_daily_minor, currency)}</strong
        >
      </section>
      <section class="panel">
        <span>Largest expense · {currency}</span><strong
          >{stats.largest_expense
            ? money(stats.largest_expense.amount_minor, currency)
            : "—"}</strong
        >
      </section>{/each}
  </div>{/if}
<div class="panel chart">
  <h2>Spending over time</h2>
  <div class="chart-area">
    <canvas bind:this={canvas} aria-label="Spending over time"></canvas>
  </div>
</div>
