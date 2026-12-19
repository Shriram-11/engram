<script lang="ts">
  import { onMount, type Snippet } from "svelte";
  let {
    title,
    subtitle = "",
    variant = "modal",
    busy = false,
    onClose,
    children,
  }: {
    title: string;
    subtitle?: string;
    variant?: "modal" | "drawer";
    busy?: boolean;
    onClose: () => void;
    children: Snippet;
  } = $props();
  let dialog: HTMLDialogElement;
  const id = $props.id();
  onMount(() => {
    const previous =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    dialog.showModal();
    return () => {
      dialog.close();
      if (previous?.isConnected) previous.focus();
    };
  });
  function cancel(event: Event) {
    event.preventDefault();
    if (!busy) onClose();
  }
</script>

<dialog
  bind:this={dialog}
  class:drawer={variant === "drawer"}
  aria-labelledby={id}
  oncancel={cancel}
>
  <div class="heading">
    <div>
      <h2 {id}>{title}</h2>
      {#if subtitle}<p>{subtitle}</p>{/if}
    </div>
    <button
      type="button"
      class="close"
      aria-label="Close"
      disabled={busy}
      onclick={onClose}>×</button
    >
  </div>
  <div class="content">{@render children()}</div>
</dialog>

<style>
  dialog {
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--surface);
    color: var(--text);
    padding: 0;
    width: min(500px, calc(100vw - 32px));
    max-height: calc(100dvh - 32px);
    box-shadow: 0 16px 48px var(--shadow);
  }
  dialog::backdrop {
    background: var(--backdrop);
  }
  dialog.drawer {
    margin: 0 0 0 auto;
    width: min(480px, 100vw);
    height: 100dvh;
    max-height: 100dvh;
    border-radius: 0;
  }
  dialog.drawer[open] {
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .heading {
    flex-shrink: 0;
    margin: 0;
    display: flex;
    align-items: start;
    justify-content: space-between;
    gap: 16px;
    padding: 20px 22px 16px;
    border-bottom: 1px solid var(--line);
  }
  h2 {
    font-size: 17px;
    margin: 0;
  }
  p {
    color: var(--muted);
    font-size: 13px;
    margin: 5px 0 0;
  }
  .close {
    border: 0;
    padding: 0 4px;
    line-height: 1;
    font-size: 24px;
    color: var(--muted);
  }
  .content {
    min-height: 0;
    overflow: auto;
    padding: 20px 22px;
  }
  .drawer .content {
    flex: 1;
  }
</style>
