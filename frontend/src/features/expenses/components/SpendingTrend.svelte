<script lang="ts">
  import { Chart, registerables } from "chart.js";
  import { money } from "../../../lib/format";
  Chart.register(...registerables);
  let {
    trend,
    currency,
    granularity,
  }: {
    trend: { date: string; total_minor: number }[];
    currency: string;
    granularity: string;
  } = $props();
  const shortDate = (value: string) => {
    const date = new Date(`${value.slice(0, 10)}T00:00:00Z`);
    if (Number.isNaN(date.getTime())) return value;
    return new Intl.DateTimeFormat("en-IN", {
      timeZone: "UTC",
      ...(granularity === "year"
        ? { year: "numeric" }
        : granularity === "month"
          ? { month: "short", year: "2-digit" }
          : { day: "numeric", month: "short" }),
    }).format(date);
  };
  let canvas = $state<HTMLCanvasElement>();
  $effect(() => {
    if (!canvas) return;
    const colors = getComputedStyle(document.documentElement);
    const token = (name: string) => colors.getPropertyValue(name).trim();
    const chart = new Chart(canvas, {
      type: "bar",
      data: {
        labels: trend.map((item) => shortDate(item.date)),
        datasets: [
          {
            data: trend.map((item) => item.total_minor),
            backgroundColor: token("--accent"),
            borderRadius: 3,
            maxBarThickness: 32,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: token("--elevated"),
            titleColor: token("--text"),
            bodyColor: token("--text"),
            borderColor: token("--line"),
            borderWidth: 1,
            callbacks: {
              label: (context) => money(context.parsed.y ?? 0, currency),
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: {
              maxTicksLimit: 7,
              maxRotation: 0,
              color: token("--muted"),
            },
          },
          y: {
            beginAtZero: true,
            grid: { color: token("--chart-grid") },
            ticks: {
              maxTicksLimit: 4,
              color: token("--muted"),
              callback: (value) =>
                new Intl.NumberFormat("en-IN", {
                  style: "currency",
                  currency,
                  notation: "compact",
                  maximumFractionDigits: 1,
                }).format(Number(value) / 100),
            },
          },
        },
      },
    });
    const observer = new MutationObserver(() => {
      chart.data.datasets[0].backgroundColor = token("--accent");
      const scales = chart.options.scales;
      if (scales?.x?.ticks) scales.x.ticks.color = token("--muted");
      if (scales?.y?.ticks) scales.y.ticks.color = token("--muted");
      if (scales?.y?.grid) scales.y.grid.color = token("--chart-grid");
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
  <h3>Spending trend <small>· {granularity} </small></h3>
  {#if trend.length}
    <div class="chart">
      <canvas bind:this={canvas} aria-label="Spending trend in {currency}"
      ></canvas>
    </div>
  {:else}
    <p>No spending in this period.</p>
  {/if}
</section>

<style>
  section {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 15px;
    min-width: 0;
    min-height: 225px;
  }
  h3 {
    font-size: 0.9rem;
    margin: 0 0 12px;
    color: var(--text);
  }
  small {
    color: var(--muted);
    font-weight: 400;
    text-transform: capitalize;
  }
  .chart {
    height: 180px;
  }
  p {
    color: var(--muted);
    font-size: 0.85rem;
  }
</style>
