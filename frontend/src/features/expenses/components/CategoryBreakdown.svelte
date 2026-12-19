<script lang="ts">
  import { money } from "../../../lib/format";
  let {
    categories,
    total,
    currency,
    onSelect,
  }: {
    categories: Record<string, number>;
    total: number;
    currency: string;
    onSelect: (category: string) => void;
  } = $props();
  let entries = $derived(
    Object.entries(categories).sort((a, b) => b[1] - a[1]),
  );
</script>

<section>
  <h3>Spending by category <small>· {currency} </small></h3>
  {#if entries.length}
    <div class="bars">
      {#each entries as [category, amount]}
        <button type="button" onclick={() => onSelect(category)}
          ><span class="row"
            ><span class="name">{category} </span><span
              >{money(amount, currency)} · {total
                ? Math.round((amount / total) * 100)
                : 0}%</span
            ></span
          ><span class="track"
            ><span
              class="fill"
              style:width="{total
                ? Math.max(0, Math.min(100, (amount / total) * 100))
                : 0}%"
            ></span></span
          ></button
        >
      {/each}
    </div>
  {:else}
    <p>No categories in this period.</p>
  {/if}
</section>

<style>
  section {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 15px;
    min-width: 0;
    min-height: 225px;
  }
  h3 {
    font-size: 0.9rem;
    margin: 0 0 12px;
    color: var(--text);
  }
  small {
    color: var(--muted);
    font-weight: 400;
  }
  .bars {
    max-height: 180px;
    overflow: auto;
  }
  button {
    display: block;
    width: 100%;
    border: 0;
    background: transparent;
    text-align: left;
    padding: 4px 0;
    cursor: pointer;
    color: var(--text);
    font: inherit;
    font-size: 0.75rem;
  }
  button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .row {
    display: flex;
    justify-content: space-between;
    gap: 8px;
  }
  .name {
    text-transform: capitalize;
  }
  .track {
    display: block;
    background: var(--elevated);
    height: 5px;
    border-radius: 4px;
    margin-top: 4px;
  }
  .fill {
    display: block;
    background: var(--accent);
    height: 100%;
    border-radius: 4px;
  }
  p {
    color: var(--muted);
    font-size: 0.85rem;
  }
</style>
