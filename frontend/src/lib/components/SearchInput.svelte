<script lang="ts">
  let {
    value,
    onChange,
    placeholder = "Search expenses",
  }: {
    value: string;
    onChange: (value: string) => void;
    placeholder?: string;
  } = $props();
</script>

<label class="search"
  ><span class="sr-only">{placeholder}</span><span aria-hidden="true">⌕</span
  ><input
    type="search"
    {value}
    {placeholder}
    oninput={(event) => onChange(event.currentTarget.value)}
  /></label
>

<style>
  .search {
    display: flex;
    align-items: center;
    gap: 8px;
    border: 1px solid var(--line);
    border-radius: 8px;
    padding: 0 10px;
    color: var(--muted);
    background: var(--elevated);
  }
  input {
    border: 0;
    background: transparent;
    outline: 0;
    min-width: 0;
    width: 100%;
    padding: 9px 0;
    font: inherit;
    color: var(--text);
  }
  input::placeholder {
    color: var(--muted);
    opacity: 1;
  }
  .search:focus-within {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
</style>
