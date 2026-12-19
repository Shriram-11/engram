<script lang="ts">
  import type { FinanceCurrencyOverview } from "../../../lib/api/client";
  import { money } from "../../../lib/format";
  let { data, currency }: { data: FinanceCurrencyOverview; currency: string } =
    $props();
</script>

<section>
  <h2>Income allocation</h2>
  {#if data.income_minor > 0}<ul>
      <li>
        Spent {money(data.spending_minor, currency)} · {data.spending_percent}%
        of income
      </li>
      <li>
        Invested {money(data.invested_minor, currency)} · {data.invested_percent}%
        of income
      </li>
      <li>
        {data.remaining_minor < 0 ? "Deficit" : "Remaining"}
        {money(data.remaining_minor, currency)} · {data.remaining_percent}% of
        income
      </li>
    </ul>{:else}<p>
      Log income to see how spending and investments compare to it.
    </p>{/if}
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
  ul {
    padding-left: 20px;
    line-height: 1.6;
  }
  li {
    padding: 10px 0;
    border-bottom: 1px solid var(--line);
  }
  p {
    color: var(--muted);
  }
</style>
