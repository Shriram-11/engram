<script lang="ts">
  import { Chart, registerables } from "chart.js";
  import type { FinanceCurrencyOverview } from "../../../lib/api/client";
  import { money } from "../../../lib/format";
  Chart.register(...registerables);
  let { data, currency }: { data: FinanceCurrencyOverview; currency: string } =
    $props();
  let categories = $derived(
    Object.entries(data.by_category).sort((a, b) => b[1] - a[1]),
  );
  let canvas = $state<HTMLCanvasElement>();
  const colors = [
    "#a7a8ed",
    "#82cba7",
    "#d895a1",
    "#d9bfa5",
    "#8e99aa",
    "#7caec2",
    "#be96c1",
    "#bdab75",
    "#8eb8a4",
    "#d09883",
    "#9499bd",
  ];
  $effect(() => {
    if (!canvas || !categories.length) return;
    const style = getComputedStyle(document.documentElement);
    const token = (name: string) => style.getPropertyValue(name).trim();
    const chart = new Chart(canvas, {
      type: "doughnut",
      data: {
        labels: categories.map((x) => x[0]),
        datasets: [
          {
            data: categories.map((x) => x[1]),
            backgroundColor: categories.map(
              (_, i) => colors[i % colors.length],
            ),
            borderWidth: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "68%",
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: token("--elevated"),
            titleColor: token("--text"),
            bodyColor: token("--text"),
            borderColor: token("--line"),
            borderWidth: 1,
            callbacks: {
              label: (ctx) => `${ctx.label}: ${money(ctx.parsed, currency)}`,
            },
          },
        },
      },
    });
    const observer = new MutationObserver(() => {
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
  <h2>Spending by category</h2>
  {#if categories.length}<div class="content">
      <div class="chart">
        <canvas
          bind:this={canvas}
          aria-label="Spending by category in {currency}"
        ></canvas>
      </div>
      <div class="legend">
        {#each categories as [name, amount], i}<div>
            <span class="swatch" style:background={colors[i % colors.length]}
            ></span><span class="name">{name}</span><strong
              >{money(amount, currency)}</strong
            ><small
              >{data.spending_minor
                ? ((amount / data.spending_minor) * 100).toFixed(1)
                : 0}%</small
            >
          </div>{/each}
      </div>
    </div>{:else}<p>No spending in this period.</p>{/if}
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
  .content {
    display: flex;
    align-items: center;
    gap: 20px;
    margin-top: 18px;
  }
  .chart {
    width: 150px;
    height: 150px;
    flex: none;
  }
  .legend {
    flex: 1;
    min-width: 0;
  }
  .legend div {
    display: flex;
    align-items: center;
    gap: 8px;
    border-bottom: 1px solid var(--line);
    padding: 7px 0;
    font-size: 0.82rem;
  }
  .swatch {
    width: 10px;
    height: 10px;
    border-radius: 3px;
    flex: none;
  }
  .name {
    flex: 1;
    text-transform: capitalize;
  }
  .legend strong {
    font-weight: 500;
  }
  .legend small {
    color: var(--muted);
  }
  p {
    color: var(--muted);
  }
  @media (max-width: 500px) {
    .content {
      flex-wrap: wrap;
    }
    .legend {
      min-width: 180px;
    }
  }
</style>
