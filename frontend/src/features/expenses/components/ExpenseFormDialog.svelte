<script lang="ts">
  import { untrack } from "svelte";
  import Dialog from "../../../lib/components/Dialog.svelte";
  import {
    api,
    categories,
    currencies,
    type Expense,
  } from "../../../lib/api/client";
  import { dateInKolkata } from "../../../lib/format";
  let {
    expense,
    onClose,
    onSaved,
  }: { expense: Expense | null; onClose: () => void; onSaved: () => void } =
    $props();
  const initialExpense = untrack(() => expense);
  const initialDate = initialExpense
    ? dateInKolkata(initialExpense.expense_date)
    : dateInKolkata(new Date().toISOString());
  let name = $state(initialExpense?.name ?? "");
  let amount = $state(
    initialExpense ? (initialExpense.amount_minor / 100).toFixed(2) : "",
  );
  let currency = $state(initialExpense?.currency ?? "INR");
  let category = $state(initialExpense?.category ?? "");
  let expenseDate = $state(initialDate);
  let description = $state(initialExpense?.description ?? "");
  let busy = $state(false);
  let error = $state("");
  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (busy) return;
    if (!name.trim()) {
      error = "Enter a name.";
      return;
    }
    if (
      !/^\d+(\.\d{1,2})?$/.test(amount.trim()) ||
      Number(amount) <= 0 ||
      Number(amount) > 1_000_000_000
    ) {
      error =
        "Enter an amount greater than zero and up to 1,000,000,000, with at most two decimal places.";
      return;
    }
    if (!expenseDate) {
      error = "Enter a date.";
      return;
    }
    busy = true;
    error = "";
    try {
      const data = {
        name: name.trim(),
        amount: amount.trim(),
        currency,
        category,
        description: description.trim(),
        expense_date:
          expense && expenseDate === initialDate
            ? expense.expense_date
            : expenseDate,
      };
      if (expense) await api.update(expense.id, data);
      else await api.create(data);
      onSaved();
    } catch (e) {
      error = e instanceof Error ? e.message : "Could not save expense.";
    } finally {
      busy = false;
    }
  }
</script>

<Dialog title={expense ? "Edit expense" : "Add expense"} {busy} {onClose}>
  <form onsubmit={submit}>
    <label>Name<input bind:value={name} required maxlength="100" /></label>
    <div class="row">
      <label
        >Amount<input
          bind:value={amount}
          required
          inputmode="decimal"
          placeholder="0.00"
        /></label
      ><label
        >Currency<select bind:value={currency} required
          >{#each currencies as item}<option value={item}>{item}</option
            >{/each}</select
        ></label
      >
    </div>
    <div class="row">
      <label
        >Category<select bind:value={category} required
          ><option value="" disabled>Select category</option
          >{#each categories as item}<option value={item}>{item}</option
            >{/each}</select
        ></label
      ><label>Date<input type="date" bind:value={expenseDate} required /></label
      >
    </div>
    <label
      >Description (optional)<textarea
        bind:value={description}
        rows="3"
        maxlength="500"
      ></textarea></label
    >
    {#if error}<p class="error" role="alert">{error}</p>{/if}
    <div class="actions">
      <button class="btn-ghost" type="button" onclick={onClose} disabled={busy}
        >Cancel</button
      ><button class="primary btn-primary" type="submit" disabled={busy}
        >{busy ? "Saving…" : "Save expense"}</button
      >
    </div>
  </form>
</Dialog>

<style>
  form {
    display: grid;
    gap: 15px;
  }
  label {
    display: grid;
    gap: 6px;
    font-size: 13px;
    font-weight: 600;
    color: var(--text);
    min-width: 0;
  }
  input,
  select,
  textarea {
    width: 100%;
    min-width: 0;
    padding: 9px 10px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-weight: 400;
  }
  select {
    text-transform: capitalize;
  }
  textarea {
    resize: vertical;
  }
  .row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 4px;
  }
  .primary {
    background: var(--accent);
    color: var(--accent-foreground);
    border-color: var(--accent);
  }
  .error {
    color: var(--danger);
    margin: 0;
  }
  @media (max-width: 400px) {
    .row {
      grid-template-columns: 1fr;
    }
  }
</style>
