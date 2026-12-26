<script lang="ts">
  import { tick } from "svelte";
  import Dialog from "../../../lib/components/Dialog.svelte";
  import {
    api,
    ApiError,
    categories,
    currencies,
    type ExpenseInput,
  } from "../../../lib/api/client";
  import { dateInKolkata } from "../../../lib/format";

  let {
    onClose,
    onSaved,
  }: { onClose: () => void; onSaved: (count: number) => void } = $props();
  type Field =
    | "name"
    | "amount"
    | "category"
    | "expense_date"
    | "currency"
    | "description";
  type Row = ExpenseInput & {
    id: number;
    errors: Partial<Record<Field, string>>;
  };

  let nextId = 1;
  let rows: Row[] = $state([
    {
      id: nextId++,
      name: "",
      amount: "",
      currency: "INR",
      category: "",
      expense_date: dateInKolkata(new Date().toISOString()),
      description: "",
      errors: {},
    },
  ]);
  let busy = $state(false);
  let error = $state("");
  let form: HTMLFormElement;

  function addRow() {
    const previous = rows[rows.length - 1];
    rows.push({
      id: nextId++,
      name: "",
      amount: "",
      currency: previous.currency,
      category: "",
      expense_date: previous.expense_date,
      description: "",
      errors: {},
    });
  }

  function validate(row: Row): boolean {
    row.errors = {};
    if (!row.name.trim()) row.errors.name = "Enter a name.";
    if (
      !/^\d+(\.\d{1,2})?$/.test(row.amount.trim()) ||
      Number(row.amount) <= 0 ||
      Number(row.amount) > 1_000_000_000
    ) {
      row.errors.amount =
        "Enter an amount above zero and up to 1,000,000,000, with at most two decimal places.";
    }
    if (!row.category) row.errors.category = "Select a category.";
    if (!row.expense_date) row.errors.expense_date = "Enter a date.";
    return Object.keys(row.errors).length === 0;
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (busy) return;
    const valid = rows.map(validate).every(Boolean);
    if (!valid) {
      error = "Check the highlighted fields.";
      await tick();
      form.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
      return;
    }
    error = "";
    busy = true;
    try {
      const records: ExpenseInput[] = rows.map(
        ({ name, amount, currency, category, expense_date, description }) => ({
          name: name.trim(),
          amount: amount.trim(),
          currency,
          category,
          expense_date,
          description: description.trim(),
        }),
      );
      await api.createMany(records);
      onSaved(records.length);
    } catch (e) {
      let mapped = false;
      if (e instanceof ApiError) {
        for (const issue of e.validationIssues) {
          const [root, index, field] = issue.loc ?? [];
          if (
            root !== "body" ||
            typeof index !== "number" ||
            !rows[index] ||
            typeof field !== "string" ||
            ![
              "name",
              "amount",
              "currency",
              "category",
              "expense_date",
              "description",
            ].includes(field)
          )
            continue;
          rows[index].errors[field as Field] = issue.msg ?? "Invalid value.";
          mapped = true;
        }
      }
      if (mapped) {
        error = "Check the highlighted fields.";
        busy = false;
        await tick();
        form.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
      } else {
        error = e instanceof Error ? e.message : "Could not save expenses.";
      }
    } finally {
      busy = false;
    }
  }
</script>

<Dialog title="Add multiple expenses" {busy} {onClose}>
  <form bind:this={form} onsubmit={submit} novalidate>
    <fieldset disabled={busy}>
      {#each rows as row, index (row.id)}
        <section aria-label={`Expense ${index + 1}`}>
          <div class="row-heading">
            <h3>Expense {index + 1}</h3>
            {#if rows.length > 1}<button
                type="button"
                class="btn-ghost"
                onclick={() =>
                  (rows = rows.filter((item) => item.id !== row.id))}
                aria-label={`Remove expense ${index + 1}`}>Remove</button
              >{/if}
          </div>
          <label
            >Name<input
              bind:value={row.name}
              maxlength="100"
              aria-invalid={!!row.errors.name}
            />{#if row.errors.name}<span class="field-error"
                >{row.errors.name}</span
              >{/if}</label
          >
          <div class="row">
            <label
              >Amount<input
                bind:value={row.amount}
                inputmode="decimal"
                placeholder="0.00"
                aria-invalid={!!row.errors.amount}
              />{#if row.errors.amount}<span class="field-error"
                  >{row.errors.amount}</span
                >{/if}</label
            >
            <label
              >Currency<select
                bind:value={row.currency}
                aria-invalid={!!row.errors.currency}
                >{#each currencies as item}<option value={item}>{item}</option
                  >{/each}</select
              >{#if row.errors.currency}<span class="field-error"
                  >{row.errors.currency}</span
                >{/if}</label
            >
          </div>
          <div class="row">
            <label
              >Category<select
                bind:value={row.category}
                aria-invalid={!!row.errors.category}
                ><option value="" disabled>Select category</option
                >{#each categories as item}<option value={item}>{item}</option
                  >{/each}</select
              >{#if row.errors.category}<span class="field-error"
                  >{row.errors.category}</span
                >{/if}</label
            >
            <label
              >Date<input
                type="date"
                bind:value={row.expense_date}
                aria-invalid={!!row.errors.expense_date}
              />{#if row.errors.expense_date}<span class="field-error"
                  >{row.errors.expense_date}</span
                >{/if}</label
            >
          </div>
          <label
            >Description (optional)<textarea
              bind:value={row.description}
              rows="2"
              maxlength="500"
              aria-invalid={!!row.errors.description}
            ></textarea>{#if row.errors.description}<span class="field-error"
                >{row.errors.description}</span
              >{/if}</label
          >
        </section>
      {/each}
      <button type="button" class="btn-ghost add" onclick={addRow}
        >+ Add row</button
      >
    </fieldset>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
    <div class="actions">
      <button class="btn-ghost" type="button" onclick={onClose} disabled={busy}
        >Cancel</button
      >
      <button class="btn-primary" type="submit" disabled={busy}
        >{busy
          ? "Saving…"
          : `Save ${rows.length} ${rows.length === 1 ? "expense" : "expenses"}`}</button
      >
    </div>
  </form>
</Dialog>

<style>
  form,
  fieldset,
  section {
    display: grid;
    gap: 15px;
  }
  fieldset {
    border: 0;
    padding: 0;
    margin: 0;
    min-width: 0;
  }
  section {
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 14px;
  }
  .row-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  h3 {
    margin: 0;
    font-size: 14px;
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
  [aria-invalid="true"] {
    border-color: var(--danger);
  }
  .field-error,
  .error {
    color: var(--danger);
  }
  .field-error {
    font-size: 12px;
    font-weight: 400;
  }
  .error {
    margin: 0;
  }
  .row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }
  .add {
    justify-self: start;
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }
  @media (max-width: 400px) {
    .row {
      grid-template-columns: 1fr;
    }
  }
</style>
