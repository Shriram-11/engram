<script lang="ts">
  import type { Insights } from "../../../lib/api/client";
  let {
    insights,
    loading,
    error,
    onRetry,
  }: {
    insights: Insights | null;
    loading: boolean;
    error: string;
    onRetry: () => void;
  } = $props();
</script>

<aside aria-labelledby="insights-title">
  <h2 id="insights-title">Insights</h2>
  {#if loading}
    <p role="status">Loading insights…</p>
  {:else if error}
    <div role="alert">
      <p>{error}</p>
      <button type="button" onclick={onRetry}>Retry</button>
    </div>
  {:else if !insights || insights.bullets.length === 0}
    <p role="status">No insights for this period.</p>
  {:else}
    {#if insights.source === "fallback"}<p class="fallback" role="status">
        Showing available insights.
      </p>{/if}
    <ul>
      {#each insights.bullets as bullet (bullet.evidence_id)}<li>
          {bullet.text}
        </li>{/each}
    </ul>
  {/if}
</aside>

<style>
  aside {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 18px;
    min-width: 0;
  }
  h2 {
    font-size: 15px;
    margin: 0 0 14px;
  }
  p {
    font-size: 13px;
    color: var(--muted);
    margin: 0 0 10px;
  }
  .fallback {
    font-size: 12px;
  }
  ul {
    padding-left: 18px;
    margin: 0;
    color: var(--text);
    font-size: 13px;
    line-height: 1.5;
  }
  li + li {
    margin-top: 12px;
  }
  button {
    padding: 6px 10px;
    font-size: 13px;
  }
</style>
