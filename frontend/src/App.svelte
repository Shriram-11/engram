<script lang="ts">
  import { MessageSquare, Sun, Moon } from "@lucide/svelte";
  import FinanceOverview from "./features/finance/FinanceOverview.svelte";
  import IncomePage from "./features/income/IncomePage.svelte";
  import IncomeFormDialog from "./features/income/IncomeFormDialog.svelte";
  import DeleteIncomeDialog from "./features/income/DeleteIncomeDialog.svelte";
  import type { Income } from "./lib/api/client";
  import AppShell from "./lib/components/AppShell.svelte";
  import ExpenseDashboard from "./features/expenses/ExpenseDashboard.svelte";
  import ExpenseFormDialog from "./features/expenses/components/ExpenseFormDialog.svelte";
  import ExpenseBatchDialog from "./features/expenses/components/ExpenseBatchDialog.svelte";
  import DeleteExpenseDialog from "./features/expenses/components/DeleteExpenseDialog.svelte";
  import ChatDrawer from "./features/conversation/ChatDrawer.svelte";
  import type { Expense } from "./lib/api/client";
  function initialTheme(): "dark" | "light" {
    try {
      return localStorage.getItem("engram-theme") === "light"
        ? "light"
        : "dark";
    } catch {
      return "dark";
    }
  }
  let theme: "dark" | "light" = $state(initialTheme());
  $effect(() => {
    document.documentElement.dataset.theme = theme;
  });
  function toggleTheme() {
    theme = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("engram-theme", theme);
    } catch {
      /* Keep the current session theme. */
    }
  }
  let activePage: "overview" | "expenses" | "income" = $state("overview");
  let selectedIncome: Income | null = $state(null);
  function navigate(page: "overview" | "expenses" | "income") {
    activePage = page;
    status = "";
    window.scrollTo(0, 0);
  }
  function addExpense() {
    status = "";
    selected = null;
    overlay = "form";
  }
  function addIncome() {
    status = "";
    selectedIncome = null;
    overlay = "income-form";
  }
  let overlay:
    | "form"
    | "batch"
    | "delete"
    | "chat"
    | "income-form"
    | "income-delete"
    | null = $state(null);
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

<AppShell
  navItems={[
    { id: "overview", label: "Overview" },
    { id: "expenses", label: "Expenses" },
    { id: "income", label: "Income" },
  ]}
  {activePage}
  onNavigate={(page) => navigate(page as typeof activePage)}
>
  {#snippet actions()}
    <button
      class="chat btn-ghost"
      onclick={() => {
        status = "";
        overlay = "chat";
      }}><MessageSquare size={17} /> Chat</button
    >
    <button
      class="theme btn-ghost"
      onclick={toggleTheme}
      aria-label={theme === "dark"
        ? "Switch to light theme"
        : "Switch to dark theme"}
      title={theme === "dark"
        ? "Switch to light theme"
        : "Switch to dark theme"}
      >{#if theme === "dark"}<Sun size={17} />{:else}<Moon size={17} />{/if} Theme</button
    >
  {/snippet}
  <p class="status" role="status">{status}</p>
  {#if activePage === "overview"}
    <FinanceOverview
      {revision}
      onAddExpense={addExpense}
      onAddIncome={addIncome}
      onNavigate={navigate}
    />
  {:else if activePage === "expenses"}
    <ExpenseDashboard
      {revision}
      onAdd={addExpense}
      onAddMultiple={() => {
        status = "";
        overlay = "batch";
      }}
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
  {:else}
    <IncomePage
      {revision}
      onAdd={addIncome}
      onEdit={(income) => {
        selectedIncome = income;
        status = "";
        overlay = "income-form";
      }}
      onDelete={(income) => {
        selectedIncome = income;
        status = "";
        overlay = "income-delete";
      }}
    />
  {/if}
</AppShell>
{#if overlay === "form"}
  <ExpenseFormDialog
    expense={selected}
    onClose={() => (overlay = null)}
    onSaved={saved}
  />
{:else if overlay === "batch"}
  <ExpenseBatchDialog
    onClose={() => (overlay = null)}
    onSaved={(count) => {
      status = `${count} ${count === 1 ? "expense" : "expenses"} added.`;
      revision++;
      overlay = null;
    }}
  />
{:else if overlay === "delete" && selected}
  <DeleteExpenseDialog
    expense={selected}
    onClose={() => (overlay = null)}
    onDeleted={deleted}
  />
{:else if overlay === "income-form"}
  <IncomeFormDialog
    income={selectedIncome}
    onClose={() => (overlay = null)}
    onSaved={() => {
      status = selectedIncome ? "Income updated." : "Income added.";
      revision++;
      overlay = null;
    }}
  />
{:else if overlay === "income-delete" && selectedIncome}
  <DeleteIncomeDialog
    income={selectedIncome}
    onClose={() => (overlay = null)}
    onDeleted={() => {
      status = "Income deleted.";
      revision++;
      overlay = null;
    }}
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
  .theme,
  .chat {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .chat {
    background: transparent;
  }
</style>
