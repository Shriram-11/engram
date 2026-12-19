<script lang="ts">
  import Dialog from "../../lib/components/Dialog.svelte";
  import { api, type Income } from "../../lib/api/client";
  import { date, money } from "../../lib/format";

  let {
    income,
    onClose,
    onDeleted,
  }: { income: Income; onClose: () => void; onDeleted: () => void } = $props();
  let busy = $state(false);
  let error = $state("");

  async function remove() {
    if (busy) return;
    busy = true;
    error = "";
    try {
      await api.removeIncome(income.id);
      onDeleted();
    } catch (e) {
      error = e instanceof Error ? e.message : "Could not delete income.";
    } finally {
      busy = false;
    }
  }
</script>

<Dialog title="Delete income?" {busy} {onClose}>
  <p>
    Delete <strong>{income.source}</strong> · {money(
      income.amount_minor,
      income.currency,
    )} · {date(income.income_date)}?
  </p>
  {#if error}<p class="error" role="alert">{error}</p>{/if}
  <div class="actions">
    <button class="btn-ghost" type="button" onclick={onClose} disabled={busy}
      >Cancel</button
    >
    <button class="btn-danger" type="button" onclick={remove} disabled={busy}
      >{busy ? "Deleting…" : "Delete income"}</button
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
</style>
