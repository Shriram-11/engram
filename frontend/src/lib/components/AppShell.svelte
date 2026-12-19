<script lang="ts">
  import type { Snippet } from "svelte";
  let { children }: { children: Snippet } = $props();
</script>

<header>
  <div class="header-inner">
    <strong>Engram</strong><span class="divider"></span><span>Expenses</span>
  </div>
</header>
<main>{@render children()}</main>
