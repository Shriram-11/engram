<script lang="ts">
  import { onDestroy, tick } from "svelte";
  import Dialog from "../../lib/components/Dialog.svelte";
  import { api, type Conversation } from "../../lib/api/client";
  import ConversationResult from "./ConversationResult.svelte";

  type Message =
    | { kind: "user"; text: string }
    | { kind: "result"; result: Conversation }
    | { kind: "error"; text: string };
  type Pending = { token: string; tool: string | null };
  let { onClose, onChanged }: { onClose: () => void; onChanged: () => void } =
    $props();
  let messages: Message[] = $state([]);
  let text = $state("");
  let conversationId: string | undefined;
  let pending: Pending | null = $state(null);
  let activity = $state("");
  let busy = $derived(activity !== "");
  let transcript: HTMLDivElement | undefined = $state();
  let composer: HTMLTextAreaElement | undefined;
  let alive = true;

  function errorMessage(error: unknown) {
    return error instanceof Error
      ? error.message
      : "The request could not be completed.";
  }

  function cancelAfterClose(token: string) {
    void api.confirm(token, true).catch(() => {
      // Tokens are single-use and also expire on the server.
    });
  }

  function removePreview(token: string) {
    messages = messages.filter(
      (message) => message.kind !== "result" || message.result.token !== token,
    );
  }

  function appendResult(result: Conversation) {
    if (
      result.status === "completed" &&
      result.tool &&
      ["create", "edit", "delete"].includes(result.tool)
    )
      onChanged();
    if (!alive) {
      const token = result.token ?? result.active_confirmation?.token;
      if (token) cancelAfterClose(token);
      return;
    }
    if (result.conversation_id) conversationId = result.conversation_id;
    const nextPending =
      result.status === "confirmation" && result.token
        ? { token: result.token, tool: result.tool }
        : (result.active_confirmation ?? null);
    const superseded = pending?.token;
    if (superseded && superseded !== nextPending?.token) {
      removePreview(superseded);
    }
    messages.push({ kind: "result", result });
    pending = nextPending;
  }

  async function settle(cancel: boolean) {
    if (!pending) return;
    const token = pending.token;
    pending = null;
    removePreview(token);
    const result = await api.confirm(token, cancel);
    appendResult(result);
  }

  async function restoreComposer() {
    await tick();
    if (alive) composer?.focus();
  }

  async function send(event: SubmitEvent) {
    event.preventDefault();
    const request = text.trim();
    if (!request || busy) return;
    activity = "Working on your request…";
    try {
      messages.push({ kind: "user", text: request });
      text = "";
      appendResult(await api.conversation(request, conversationId));
    } catch (error) {
      if (alive) messages.push({ kind: "error", text: errorMessage(error) });
    } finally {
      activity = "";
      await restoreComposer();
    }
  }

  async function confirm(cancel: boolean) {
    if (!pending || busy) return;
    activity = cancel ? "Cancelling preview…" : "Applying your change…";
    try {
      await settle(cancel);
    } catch (error) {
      if (alive)
        messages.push({
          kind: "error",
          text: `${errorMessage(error)} Request a new preview to try again.`,
        });
    } finally {
      activity = "";
      await restoreComposer();
    }
  }

  async function close() {
    if (busy) return;
    if (pending) {
      activity = "Cancelling preview…";
      const token = pending.token;
      pending = null;
      try {
        await api.confirm(token, true);
      } catch {
        // The drawer may still close if the token has expired or is unreachable.
      }
    }
    if (alive) onClose();
  }

  function composerKeydown(event: KeyboardEvent) {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    if (text.trim() && !busy) composer?.form?.requestSubmit();
  }

  function confirmationLabel(tool: string | null) {
    if (tool === "delete") return "Confirm deletion";
    if (tool === "edit") return "Confirm changes";
    return "Save expenses";
  }

  $effect(() => {
    if (
      messages.length +
      Number(Boolean(activity)) +
      Number(Boolean(pending))
    ) {
      void tick().then(() => {
        if (transcript) transcript.scrollTop = transcript.scrollHeight;
      });
    }
  });

  onDestroy(() => {
    alive = false;
    if (pending) cancelAfterClose(pending.token);
  });
</script>

<Dialog
  title="Expense chat"
  subtitle="Ask about expenses or request a change."
  variant="drawer"
  {busy}
  onClose={close}
>
  <div class="chat">
    <!-- Keyboard focus allows users to scroll the transcript independently. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <div
      class="transcript"
      bind:this={transcript}
      role="log"
      aria-label="Expense conversation"
      tabindex="0"
    >
      {#if !messages.length && !busy}
        <div class="empty">
          <h3>How can I help?</h3>
          <p>Describe an expense or ask about your spending.</p>
          <div class="examples">
            <button
              type="button"
              onclick={() => {
                text = "Spent 250 INR on groceries yesterday";
                composer?.focus();
              }}>Record an expense</button
            >
            <button
              type="button"
              onclick={() => {
                text = "How much did I spend yesterday?";
                composer?.focus();
              }}>Check spending</button
            >
          </div>
        </div>
      {/if}
      {#each messages as message}
        {#if message.kind === "user"}
          <div class="bubble user"><p>{message.text}</p></div>
        {:else if message.kind === "result"}
          <div class="bubble assistant">
            <ConversationResult result={message.result} />
            {#if pending && message.result.token === pending.token}
              <div class="confirmation">
                <button
                  class="btn-ghost"
                  type="button"
                  disabled={busy}
                  onclick={() => confirm(true)}>Cancel</button
                >
                <button
                  type="button"
                  class="primary"
                  class:btn-primary={pending.tool !== "delete"}
                  class:btn-danger={pending.tool === "delete"}
                  class:danger={pending.tool === "delete"}
                  disabled={busy}
                  onclick={() => confirm(false)}
                  >{confirmationLabel(pending.tool)}</button
                >
              </div>
            {/if}
          </div>
        {:else}
          <div class="bubble error" role="alert">{message.text}</div>
        {/if}
      {/each}
      {#if activity}<p class="activity" role="status">{activity}</p>{/if}
    </div>

    <form class="composer" onsubmit={send}>
      <label for="conversation-text">Message</label>
      <!-- Native dialog autofocus makes the composer ready when the drawer opens. -->
      <!-- svelte-ignore a11y_autofocus -->
      <textarea
        id="conversation-text"
        bind:this={composer}
        bind:value={text}
        onkeydown={composerKeydown}
        placeholder="Ask about your expenses…"
        rows="3"
        maxlength="10000"
        disabled={busy}
        autofocus
        required
      ></textarea>
      <div class="composer-footer">
        <p>
          {pending?.tool === "create"
            ? "You can correct the expense before saving."
            : "Shift + Enter for a new line"}
        </p>
        <button
          type="submit"
          class="primary btn-primary"
          disabled={busy || !text.trim()}>Send</button
        >
      </div>
    </form>
  </div>
</Dialog>

<style>
  .chat {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
    gap: 16px;
  }
  .transcript {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 2px;
  }
  .transcript:focus-visible {
    outline-offset: -2px;
  }
  .empty {
    padding: 18px 8px;
  }
  .empty h3 {
    font-size: 18px;
    margin: 0 0 8px;
  }
  .empty p {
    line-height: 1.5;
    margin: 0;
  }
  .examples {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 16px;
  }
  .examples button {
    font-size: 12px;
    text-align: left;
  }
  .bubble {
    max-width: 100%;
    padding: 11px 12px;
    border-radius: var(--radius);
    overflow-wrap: anywhere;
    font-size: 14px;
  }
  .bubble p {
    margin: 0;
    color: inherit;
    white-space: pre-wrap;
    line-height: 1.45;
  }
  .user {
    align-self: flex-end;
    max-width: 90%;
    background: var(--bubble);
    color: var(--text);
  }
  .assistant {
    background: var(--elevated);
    border: 1px solid var(--line);
  }
  .error {
    background: var(--error-bg);
    border: 1px solid var(--error-border);
    color: var(--danger);
  }
  .confirmation {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 10px;
  }
  .confirmation button {
    font-size: 13px;
  }
  .activity {
    margin: 0 0 3px;
    font-size: 13px;
  }
  .composer {
    display: grid;
    gap: 8px;
    border-top: 1px solid var(--line);
    padding-top: 12px;
    flex-shrink: 0;
  }
  .composer label {
    font-size: 13px;
    font-weight: 500;
  }
  .composer textarea {
    width: 100%;
    min-height: 72px;
    max-height: 30dvh;
    resize: vertical;
    font: inherit;
    color: var(--text);
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 10px;
  }
  .composer-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
  }
  .composer-footer p {
    font-size: 12px;
    margin: 0;
  }
  .primary {
    background: var(--accent);
    color: var(--accent-foreground);
    border-color: var(--accent);
    flex-shrink: 0;
  }
  .danger {
    color: var(--danger-foreground);
    background: var(--danger-bg);
    border-color: var(--danger-bg);
  }
</style>
