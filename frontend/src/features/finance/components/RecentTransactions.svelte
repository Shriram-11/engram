<script lang="ts">
  import type { FinanceActivity } from "../../../lib/api/client";
  import { date, money } from "../../../lib/format";
  let {
    activity,
    currency,
    onAddIncome,
    onAddExpense,
    onNavigate,
  }: {
    activity: FinanceActivity[];
    currency: string;
    onAddIncome: () => void;
    onAddExpense: () => void;
    onNavigate: (page: "income" | "expenses") => void;
  } = $props();
</script>

<section>
  <div class="heading">
    <h2>Recent transactions</h2>
    <div>
      <button class="btn-ghost" onclick={onAddIncome}>+ Income</button><button
        class="btn-primary"
        onclick={onAddExpense}>+ Expense</button
      >
    </div>
  </div>
  {#if activity.length}<div class="table-wrap">
      <table>
        <thead
          ><tr
            ><th>Date</th><th>Description</th><th>Category</th><th>Amount</th
            ></tr
          ></thead
        ><tbody
          >{#each activity as item}<tr
              ><td>{date(item.date)}</td><td>{item.name}</td><td
                class="category">{item.category ?? "Income"}</td
              ><td
                class:income={item.kind === "income"}
                class:invested={item.category === "investment"}
                class:spending={item.kind === "expense" &&
                  item.category !== "investment"}
                >{item.kind === "income" ? "+" : "−"}{money(
                  item.amount_minor,
                  currency,
                )}</td
              ></tr
            >{/each}</tbody
        >
      </table>
    </div>
    <div class="links">
      <button class="btn-ghost" onclick={() => onNavigate("expenses")}
        >View expenses →</button
      ><button class="btn-ghost" onclick={() => onNavigate("income")}
        >View income →</button
      >
    </div>{:else}<p>
      No transactions in this period. Add an income or expense to get started.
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
  .heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
  }
  .heading div {
    display: flex;
    gap: 6px;
  }
  h2 {
    font-size: 1.05rem;
    margin: 0;
  }
  .table-wrap {
    overflow-x: auto;
    margin-top: 14px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    text-align: left;
    font-size: 0.86rem;
  }
  th,
  td {
    padding: 10px 6px;
    border-bottom: 1px solid var(--line);
  }
  th {
    color: var(--muted);
    font-weight: 500;
  }
  th:last-child,
  td:last-child {
    text-align: right;
    white-space: nowrap;
  }
  td:last-child {
    font-family: "Geist Mono Variable", monospace;
    font-variant-numeric: tabular-nums;
  }
  .category {
    text-transform: capitalize;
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
  .links {
    display: flex;
    margin-top: 10px;
  }
  p {
    color: var(--muted);
  }
  @media (max-width: 500px) {
    .heading {
      align-items: flex-start;
      flex-direction: column;
    }
  }
</style>
