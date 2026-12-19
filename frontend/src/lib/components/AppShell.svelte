<script lang="ts">
  import type { Snippet } from "svelte";
  let { children, actions }: { children: Snippet; actions?: Snippet } =
    $props();
</script>

<header class="app-header">
  <div class="header-inner">
    <div class="identity">
      <strong>Engram</strong><span class="divider"></span><span>Expenses</span>
    </div>
    {#if actions}<div class="actions">{@render actions()}</div>{/if}
  </div>
</header>
<main class="app-main">{@render children()}</main>

<style>
  .header-inner {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }
  .identity,
  .actions {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  @media (max-width: 420px) {
    .header-inner {
      padding-block: 10px;
    }
    .actions {
      gap: 6px;
    }
  }
</style>
