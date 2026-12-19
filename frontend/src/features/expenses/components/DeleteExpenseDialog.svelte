<script lang="ts">
  import Dialog from "../../../lib/components/Dialog.svelte";
  import { api, type Expense } from "../../../lib/api/client";
  import { date, money } from "../../../lib/format";
  let {
    expense,
    onClose,
    onDeleted,
  }: { expense: Expense; onClose: () => void; onDeleted: () => void } =
    $props();
  let busy = $state(false);
  let error = $state("");
  async function remove() {
    if (busy) return;
    busy = true;
    error = "";
    try {
      await api.remove(expense.id);
      onDeleted();
    } catch (e) {
      error = e instanceof Error ? e.message : "Could not delete expense.";
    } finally {
      busy = false;
    }
  }
</script>

<Dialog title="Delete expense?" {busy} {onClose}>
  <p>
    Delete <strong>{expense.name}</strong> · {money(
      expense.amount_minor,
      expense.currency,
    )} · {date(expense.expense_date)}?
  </p>
  {#if error}<p class="error" role="alert">{error}</p>{/if}
  <div class="actions">
    <button class="btn-ghost" type="button" onclick={onClose} disabled={busy}
      >Cancel</button
    ><button
      class="delete btn-danger"
      type="button"
      onclick={remove}
      disabled={busy}>{busy ? "Deleting…" : "Delete expense"}</button
    >
  </div>
</Dialog>

<style>
  p {
    margin: 0 0 20px;
    color: var(--text);
    font-size: 14px;
    line-height: 1.5;
  }
  .error {
    color: var(--danger);
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }
  .delete {
    background: var(--danger-bg);
    border-color: var(--danger-bg);
    color: var(--danger-foreground);
  }
</style>
