<script lang="ts">
  import { currencies, type Conversation } from "../../lib/api/client";
  import { date, money } from "../../lib/format";

  type Fields = Record<string, unknown>;
  type ExpenseRow = {
    id?: number;
    name: string;
    amount: string;
    category: string;
    expenseDate: string;
    description: string;
  };
  let { result }: { result: Conversation } = $props();

  function fields(value: unknown): Fields | null {
    return typeof value === "object" && value !== null && !Array.isArray(value)
      ? (value as Fields)
      : null;
  }

  function expense(value: unknown): ExpenseRow | null {
    const row = fields(value);
    if (
      !row ||
      typeof row.name !== "string" ||
      typeof row.currency !== "string" ||
      typeof row.category !== "string" ||
      typeof row.expense_date !== "string"
    )
      return null;
    const currency = row.currency;
    if (!currencies.some((supported) => supported === currency)) return null;
    const amount =
      typeof row.amount_minor === "number" && Number.isFinite(row.amount_minor)
        ? money(row.amount_minor, currency)
        : typeof row.amount === "string"
          ? `${currency} ${row.amount}`
          : null;
    if (!amount) return null;
    const expenseDate = Number.isNaN(Date.parse(row.expense_date))
      ? row.expense_date
      : date(row.expense_date);
    return {
      id: typeof row.id === "number" ? row.id : undefined,
      name: row.name,
      amount,
      category: row.category,
      expenseDate,
      description: typeof row.description === "string" ? row.description : "",
    };
  }

  function expenseRows(value: unknown): ExpenseRow[] {
    return Array.isArray(value)
      ? value.map(expense).filter((row): row is ExpenseRow => row !== null)
      : [];
  }

  function totals(value: unknown) {
    return Object.entries(fields(value) ?? {}).flatMap(([currency, raw]) => {
      const group = fields(raw);
      if (
        !group ||
        !currencies.some((supported) => supported === currency) ||
        typeof group.total_minor !== "number" ||
        typeof group.count !== "number"
      )
        return [];
      return [
        {
          currency,
          amount: money(group.total_minor, currency),
          count: group.count,
        },
      ];
    });
  }

  function comparisons(value: unknown) {
    return Object.entries(fields(value) ?? {}).flatMap(([currency, raw]) => {
      const group = fields(raw);
      if (
        !group ||
        !currencies.some((supported) => supported === currency) ||
        typeof group.first_minor !== "number" ||
        typeof group.second_minor !== "number" ||
        typeof group.delta_minor !== "number"
      )
        return [];
      return [
        {
          currency,
          first: money(group.first_minor, currency),
          second: money(group.second_minor, currency),
          delta: money(group.delta_minor, currency),
        },
      ];
    });
  }

  const labels: Record<string, string> = {
    start: "From",
    end: "To",
    category: "Category",
    currency: "Currency",
    name: "Expense",
    identifier: "Expense ID",
  };
  function selection(argumentsValue: Fields | null) {
    const values = [
      ...Object.entries(argumentsValue ?? {}),
      ...Object.entries(fields(argumentsValue?.filters) ?? {}),
    ];
    return values.flatMap(([key, value]) =>
      labels[key] && (typeof value === "string" || typeof value === "number")
        ? [{ label: labels[key], value }]
        : [],
    );
  }

  let selected = $derived(selection(result.arguments));
  let preview = $derived(expenseRows(result.arguments?.records));
  let before = $derived(expense(result.before));
  let after = $derived(expense(result.after));
  let saved = $derived(expenseRows(result.data));
  let updated = $derived(expense(result.data));
  let listed = $derived(expenseRows(fields(result.data)?.expenses));
  let candidates = $derived(expenseRows(result.candidates));
  let totalGroups = $derived(totals(result.data));
  let comparisonGroups = $derived(comparisons(result.data));
  let deletedId = $derived(fields(result.data)?.deleted_id);
  let firstMonth = $derived(
    typeof result.arguments?.first_month === "string"
      ? result.arguments.first_month
      : "First month",
  );
  let secondMonth = $derived(
    typeof result.arguments?.second_month === "string"
      ? result.arguments.second_month
      : "Second month",
  );

  function summary(result: Conversation): string {
    if (result.message) return result.message;
    if (result.status === "cancelled") return "Change cancelled.";
    if (result.status === "clarification")
      return "Please clarify your request.";
    if (result.status === "confirmation") {
      if (result.tool === "delete") return "Review the expense to delete.";
      if (result.tool === "edit") return "Review the proposed changes.";
      return "Review the expenses to save.";
    }
    switch (result.tool) {
      case "create":
        return "Expenses saved.";
      case "edit":
        return "Expense updated.";
      case "delete":
        return "Expense deleted.";
      case "list":
        return "Matching expenses";
      case "total":
        return "Spending totals";
      case "compare":
        return "Monthly comparison";
      default:
        return "Request completed.";
    }
  }
</script>

{#snippet expenseItem(row: ExpenseRow)}
  <li class="expense">
    <div class="expense-heading">
      <strong>{row.name}</strong>
      <strong class="amount">{row.amount}</strong>
    </div>
    <div class="expense-details">
      {#if row.id !== undefined}<span>#{row.id}</span>{/if}
      <span class="category">{row.category}</span>
      <span>{row.expenseDate}</span>
    </div>
    {#if row.description}
      <p class="description">{row.description}</p>
    {/if}
  </li>
{/snippet}

<div class="result">
  <p class="message">{summary(result)}</p>
  {#if selected.length && result.tool !== "create"}
    <dl class="selection">
      {#each selected as item}
        <div>
          <dt>{item.label}</dt>
          <dd>{item.value}</dd>
        </div>
      {/each}
    </dl>
  {/if}

  {#if result.status === "confirmation"}
    {#if result.tool === "create"}
      <ul class="rows">
        {#each preview as row}{@render expenseItem(row)}{/each}
      </ul>
    {:else if before}
      <p class="section-label">Before</p>
      <ul class="rows">{@render expenseItem(before)}</ul>
      {#if after}
        <p class="section-label">After</p>
        <ul class="rows">{@render expenseItem(after)}</ul>
      {:else if result.tool === "delete"}
        <p class="warning">This expense will be deleted on confirmation.</p>
      {/if}
    {/if}
    {#if result.defaults?.length}
      <ul class="defaults">
        {#each result.defaults as note}<li>{note}</li>{/each}
      </ul>
    {/if}
  {:else if result.candidates}
    {#if candidates.length}
      <p class="section-label">Possible matches</p>
      <ul class="rows">
        {#each candidates as row}{@render expenseItem(row)}{/each}
      </ul>
    {:else}
      <p class="empty">No matching expenses found.</p>
    {/if}
  {:else if result.status === "completed"}
    {#if result.tool === "list"}
      {#if listed.length}
        <ul class="rows">
          {#each listed as row}{@render expenseItem(row)}{/each}
        </ul>
      {:else}
        <p class="empty">No expenses found.</p>
      {/if}
    {:else if result.tool === "total"}
      {#if totalGroups.length}
        <ul class="rows">
          {#each totalGroups as group}
            <li class="expense">
              <div class="expense-heading">
                <strong>{group.currency}</strong><strong>{group.amount}</strong>
              </div>
              <div class="expense-details">
                {group.count}
                {group.count === 1 ? "expense" : "expenses"}
              </div>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="empty">No expenses found.</p>
      {/if}
    {:else if result.tool === "compare"}
      {#if comparisonGroups.length}
        <ul class="rows">
          {#each comparisonGroups as group}
            <li class="expense">
              <strong>{group.currency}</strong>
              <dl class="comparison">
                <div>
                  <dt>{firstMonth}</dt>
                  <dd>{group.first}</dd>
                </div>
                <div>
                  <dt>{secondMonth}</dt>
                  <dd>{group.second}</dd>
                </div>
                <div>
                  <dt>Change</dt>
                  <dd>{group.delta}</dd>
                </div>
              </dl>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="empty">No expenses in either month.</p>
      {/if}
    {:else if result.tool === "create" && saved.length}
      <ul class="rows">
        {#each saved as row}{@render expenseItem(row)}{/each}
      </ul>
    {:else if result.tool === "edit" && updated}
      <ul class="rows">{@render expenseItem(updated)}</ul>
    {:else if result.tool === "delete" && typeof deletedId === "number"}
      <p class="empty">Expense #{deletedId} was deleted.</p>
    {/if}
  {/if}
</div>

<style>
  .result {
    display: grid;
    gap: 8px;
    overflow-wrap: anywhere;
  }
  p,
  ul,
  dl,
  dd {
    margin: 0;
  }
  .message {
    color: var(--text);
    font-weight: 500;
    white-space: pre-wrap;
  }
  .selection {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 12px;
    color: var(--muted);
    font-size: 12px;
  }
  .selection div {
    display: flex;
    gap: 4px;
  }
  .selection dd {
    color: var(--text);
  }
  .rows {
    display: grid;
    gap: 1px;
    padding: 0;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--line);
    overflow: hidden;
    list-style: none;
  }
  .expense {
    display: grid;
    gap: 5px;
    background: var(--surface);
    padding: 10px;
    font-size: 13px;
  }
  .expense-heading {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }
  strong {
    font-weight: 600;
  }
  .amount {
    white-space: nowrap;
  }
  .expense-details {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 10px;
    color: var(--muted);
    font-size: 12px;
  }
  .category {
    text-transform: capitalize;
  }
  .description {
    font-size: 12px;
    white-space: pre-wrap;
  }
  .section-label,
  .empty,
  .defaults,
  .warning {
    font-size: 12px;
    color: var(--muted);
  }
  .section-label {
    font-weight: 600;
  }
  .defaults {
    padding-left: 18px;
    line-height: 1.5;
  }
  .warning {
    color: var(--danger);
  }
  .comparison {
    display: grid;
    gap: 5px;
  }
  .comparison div {
    display: flex;
    justify-content: space-between;
    gap: 8px;
  }
  .comparison dt {
    color: var(--muted);
  }
  .comparison dd {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
</style>
