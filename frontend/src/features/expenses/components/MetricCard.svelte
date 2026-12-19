<script lang="ts">
  let {
    label,
    value,
    detail = "",
  }: { label: string; value: string; detail?: string } = $props();
</script>

<article>
  <span>{label} </span><strong>{value} </strong><small
    >{detail || "\u00a0"}
  </small>
</article>

<style>
  article {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 14px 16px;
    min-width: 0;
  }
  span {
    display: block;
    color: var(--muted);
    font-size: 0.78rem;
  }
  strong {
    display: block;
    font-size: 1.35rem;
    font-variant-numeric: tabular-nums;
    margin: 6px 0;
    color: var(--text);
    overflow-wrap: anywhere;
  }
  small {
    display: block;
    color: var(--muted);
    font-size: 0.75rem;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
</style>
