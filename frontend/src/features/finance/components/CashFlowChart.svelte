<script lang="ts">
  import { Chart, registerables } from "chart.js";
  import type {
    FinanceCurrencyOverview,
    FinanceOverview,
  } from "../../../lib/api/client";
  import { money } from "../../../lib/format";
  Chart.register(...registerables);
  let {
    data,
    currency,
    granularity,
  }: {
    data: FinanceCurrencyOverview;
    currency: string;
    granularity: FinanceOverview["granularity"];
  } = $props();
  let canvas = $state<HTMLCanvasElement>();
  $effect(() => {
    if (!canvas || !data.trend.length) return;
    const style = getComputedStyle(document.documentElement);
    const token = (name: string) => style.getPropertyValue(name).trim();
    const label = (value: string) =>
      new Intl.DateTimeFormat("en-IN", {
        timeZone: "UTC",
        ...(granularity === "year"
          ? { year: "numeric" }
          : granularity === "month"
            ? { month: "short", year: "2-digit" }
            : { day: "numeric", month: "short" }),
      }).format(new Date(value.slice(0, 10) + "T00:00:00Z"));
    const chart = new Chart(canvas, {
      type: "bar",
      data: {
        labels: data.trend.map((x) => label(x.date)),
        datasets: [
          {
            label: "Income",
            data: data.trend.map((x) => x.income_minor),
            backgroundColor: token("--finance-income"),
          },
          {
            label: "Spending",
            data: data.trend.map((x) => x.spending_minor),
            backgroundColor: token("--finance-spending"),
          },
          {
            label: "Invested",
            data: data.trend.map((x) => x.invested_minor),
            backgroundColor: token("--finance-invested"),
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: token("--text"), boxWidth: 10 } },
          tooltip: {
            backgroundColor: token("--elevated"),
            titleColor: token("--text"),
            bodyColor: token("--text"),
            borderColor: token("--line"),
            borderWidth: 1,
            callbacks: {
              label: (ctx) =>
                `${ctx.dataset.label}: ${money(ctx.parsed.y ?? 0, currency)}`,
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: {
              color: token("--muted"),
              maxTicksLimit: 7,
              maxRotation: 0,
            },
          },
          y: {
            beginAtZero: true,
            grid: { color: token("--chart-grid") },
            ticks: {
              color: token("--muted"),
              maxTicksLimit: 4,
              callback: (value) =>
                new Intl.NumberFormat("en-IN", { notation: "compact" }).format(
                  Number(value) / 100,
                ),
            },
          },
        },
      },
    });
    const observer = new MutationObserver(() => {
      chart.data.datasets.forEach(
        (dataset, i) =>
          (dataset.backgroundColor = token(
            ["--finance-income", "--finance-spending", "--finance-invested"][i],
          )),
      );
      const scales = chart.options.scales;
      if (scales?.x?.ticks) scales.x.ticks.color = token("--muted");
      if (scales?.y?.ticks) scales.y.ticks.color = token("--muted");
      if (scales?.y?.grid) scales.y.grid.color = token("--chart-grid");
      const legend = chart.options.plugins?.legend;
      if (legend?.labels) legend.labels.color = token("--text");
      const tooltip = chart.options.plugins?.tooltip;
      if (tooltip) {
        tooltip.backgroundColor = token("--elevated");
        tooltip.titleColor = token("--text");
        tooltip.bodyColor = token("--text");
        tooltip.borderColor = token("--line");
      }
      chart.update();
    });
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    return () => {
      observer.disconnect();
      chart.destroy();
    };
  });
</script>

<section>
  <h2>Cash flow</h2>
  {#if data.trend.length}<div class="chart">
      <canvas bind:this={canvas} aria-label="Cash flow in {currency}"></canvas>
    </div>{:else}<p>No activity in this period.</p>{/if}
</section>

<style>
  section {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 18px;
    min-width: 0;
  }
  h2 {
    font-size: 1.05rem;
    margin: 0;
  }
  .chart {
    height: 220px;
    margin-top: 12px;
  }
  p {
    color: var(--muted);
  }
</style>
