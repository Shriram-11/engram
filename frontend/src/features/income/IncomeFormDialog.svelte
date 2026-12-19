<script lang="ts">
  import { untrack } from "svelte";
  import Dialog from "../../lib/components/Dialog.svelte";
  import {
    api,
    currencies,
    type Income,
    type IncomeInput,
  } from "../../lib/api/client";
  import { dateInKolkata } from "../../lib/format";

  let {
    income,
    onClose,
    onSaved,
  }: { income: Income | null; onClose: () => void; onSaved: () => void } =
    $props();
  const initialIncome = untrack(() => income);
  const initialDate = dateInKolkata(
    initialIncome?.income_date ?? new Date().toISOString(),
  );
  let source = $state(initialIncome?.source ?? "");
  let amount = $state(
    initialIncome ? (initialIncome.amount_minor / 100).toFixed(2) : "",
  );
  let currency = $state(initialIncome?.currency ?? "INR");
  let incomeDate = $state(initialDate);
  let description = $state(initialIncome?.description ?? "");
  let busy = $state(false);
  let error = $state("");

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (busy) return;
    if (!source.trim() || source.trim().length > 100) {
      error = "Enter an income source with up to 100 characters.";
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
    if (!incomeDate) {
      error = "Enter a date.";
      return;
    }
    if (description.trim().length > 500) {
      error = "Enter a description with up to 500 characters.";
      return;
    }
    busy = true;
    error = "";
    try {
      const data: IncomeInput = {
        source: source.trim(),
        amount: amount.trim(),
        currency,
        description: description.trim(),
        income_date:
          initialIncome && incomeDate === initialDate
            ? initialIncome.income_date
            : incomeDate,
      };
      if (initialIncome) await api.updateIncome(initialIncome.id, data);
      else await api.createIncome(data);
      onSaved();
    } catch (e) {
      error = e instanceof Error ? e.message : "Could not save income.";
    } finally {
      busy = false;
    }
  }
</script>

<Dialog title={income ? "Edit income" : "Add income"} {busy} {onClose}>
  <form onsubmit={submit}>
    <label
      >Source<input
        bind:value={source}
        required
        maxlength="100"
        placeholder="Salary, freelance, refund…"
        disabled={busy}
      /></label
    >
    <div class="row">
      <label
        >Amount<input
          bind:value={amount}
          required
          inputmode="decimal"
          placeholder="0.00"
          disabled={busy}
        /></label
      >
      <label
        >Currency<select bind:value={currency} required disabled={busy}>
          {#each currencies as item}<option value={item}>{item}</option>{/each}
        </select></label
      >
    </div>
    <label
      >Date<input
        type="date"
        bind:value={incomeDate}
        required
        disabled={busy}
      /></label
    >
    <label
      >Description (optional)<textarea
        bind:value={description}
        rows="3"
        maxlength="500"
        disabled={busy}
      ></textarea></label
    >
    {#if error}<p class="error" role="alert">{error}</p>{/if}
    <div class="actions">
      <button class="btn-ghost" type="button" onclick={onClose} disabled={busy}
        >Cancel</button
      >
      <button class="btn-primary" type="submit" disabled={busy}
        >{busy ? "Saving…" : "Save income"}</button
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
