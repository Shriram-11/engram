<script lang="ts">
  import AppShell from "./lib/components/AppShell.svelte";
  import ExpenseDashboard from "./features/expenses/ExpenseDashboard.svelte";
  import ExpenseFormDialog from "./features/expenses/components/ExpenseFormDialog.svelte";
  import DeleteExpenseDialog from "./features/expenses/components/DeleteExpenseDialog.svelte";
  import ChatDrawer from "./features/conversation/ChatDrawer.svelte";
  import type { Expense } from "./lib/api/client";
  let overlay: "form" | "delete" | "chat" | null = $state(null);
  let selected: Expense | null = $state(null);
  let revision = $state(0);
  let status = $state("");
  function saved() {
    status = selected ? "Expense updated." : "Expense added.";
    revision++;
    overlay = null;
  }
  function deleted() {
    status = "Expense deleted.";
    revision++;
    overlay = null;
  }
</script>

<AppShell>
  {#snippet actions()}
    <button
      class="chat"
      onclick={() => {
        status = "";
        overlay = "chat";
      }}>Chat</button
    >
    <button
      class="add"
      onclick={() => {
        status = "";
        selected = null;
        overlay = "form";
      }}
      aria-label="Add expense"
      ><span aria-hidden="true">+</span> Add expense</button
    >
  {/snippet}
  <p class="status" role="status">{status}</p>
  <ExpenseDashboard
    {revision}
    onEdit={(expense) => {
      status = "";
      selected = expense;
      overlay = "form";
    }}
    onDelete={(expense) => {
      status = "";
      selected = expense;
      overlay = "delete";
    }}
  />
</AppShell>
{#if overlay === "form"}
  <ExpenseFormDialog
    expense={selected}
    onClose={() => (overlay = null)}
    onSaved={saved}
  />
{:else if overlay === "delete" && selected}
  <DeleteExpenseDialog
    expense={selected}
    onClose={() => (overlay = null)}
    onDeleted={deleted}
  />
{:else if overlay === "chat"}
  <ChatDrawer onClose={() => (overlay = null)} onChanged={() => revision++} />
{/if}

<style>
  .status:empty {
    display: none;
  }
  .status {
    color: var(--muted);
  }
  .add {
    background: var(--accent, #16745b);
    color: white;
    border-color: transparent;
  }
  .chat {
    background: transparent;
  }
</style>
