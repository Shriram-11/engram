<script lang="ts">
  import type { FinanceCurrencyOverview } from "../../../lib/api/client";
  import { money } from "../../../lib/format";
  let { data, currency }: { data: FinanceCurrencyOverview; currency: string } =
    $props();
  const percent = (value: number | null) =>
    value == null ? "No income logged" : `${value}% of income`;
  let cards = $derived([
    {
      name: "Income",
      amount: data.income_minor,
      detail: `${data.income_count} entries`,
      color: "income",
    },
    {
      name: "Spending",
      amount: data.spending_minor,
      detail: percent(data.spending_percent),
      color: "spending",
    },
    {
      name: "Invested",
      amount: data.invested_minor,
      detail: percent(data.invested_percent),
      color: "invested",
    },
    {
      name: "Remaining",
      amount: data.remaining_minor,
      detail:
        percent(data.remaining_percent) +
        (data.remaining_minor < 0 ? " · deficit" : ""),
      color: data.remaining_minor < 0 ? "spending" : "remaining",
    },
  ]);
</script>

<div class="metrics">
  {#each cards as card}<section>
      <span>{card.name}</span><strong class={card.color}
        >{money(card.amount, currency)}</strong
      ><small>{card.detail}</small>
    </section>{/each}
</div>

<style>
  .metrics {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
  }
  section {
    display: grid;
    gap: 10px;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 18px;
    min-width: 0;
  }
  strong {
    font:
      600 1.65rem "Geist Mono Variable",
      monospace;
    font-variant-numeric: tabular-nums;
    overflow-wrap: anywhere;
  }
  small {
    color: var(--muted);
  }
  .income {
    color: var(--finance-income);
  }
  .spending {
    color: var(--finance-spending);
  }
  .invested {
    color: var(--finance-invested);
  }
  .remaining {
    color: var(--finance-remaining);
  }
  @media (max-width: 900px) {
    .metrics {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
  @media (max-width: 500px) {
    strong {
      font-size: 1.2rem;
    }
  }
</style>
