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
    const chart = new Chart(canvas, {
      type: "bar",
      data: {
        labels: trend.map((item) => shortDate(item.date)),
        datasets: [
          {
            data: trend.map((item) => item.total_minor),
            backgroundColor: "#3b8277",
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
            callbacks: {
              label: (context) => money(context.parsed.y ?? 0, currency),
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { maxTicksLimit: 7, maxRotation: 0 },
          },
          y: {
            beginAtZero: true,
            ticks: {
              maxTicksLimit: 4,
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
    return () => chart.destroy();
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
    color: #263a35;
  }
  small {
    color: #798782;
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
