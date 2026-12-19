<script lang="ts">
  import { ChartNoAxesColumn, CreditCard, ArrowDownUp } from "@lucide/svelte";
  import type { Snippet } from "svelte";
  let {
    children,
    actions,
    navItems = [{ id: "expenses", label: "Expenses" }],
    activePage = "expenses",
    onNavigate = () => {},
  }: {
    children: Snippet;
    actions?: Snippet;
    navItems?: { id: string; label: string }[];
    activePage?: string;
    onNavigate?: (id: string) => void;
  } = $props();
  let open = $state(false);
</script>

<svelte:window
  onkeydown={(event) => {
    if (event.key === "Escape") open = false;
  }}
/>
<div class="shell">
  <button
    class="mobile-toggle"
    aria-expanded={open}
    aria-controls="sidebar"
    onclick={() => (open = !open)}>{open ? "Close menu" : "☰ Menu"}</button
  >
  {#if open}<button
      class="scrim"
      aria-label="Close menu"
      onclick={() => (open = false)}
    ></button>{/if}
  <aside id="sidebar" class:open>
    <div class="brand"><span class="mark">✳</span> Engram</div>
    <nav aria-label="Main navigation">
      <div class="group">FINANCE</div>
      {#each navItems as item}
        <button
          class:active={activePage === item.id}
          aria-current={activePage === item.id ? "page" : undefined}
          onclick={() => {
            onNavigate(item.id);
            open = false;
          }}
          ><span class="nav-icon" aria-hidden="true"
            >{#if item.id === "overview"}<ChartNoAxesColumn
                size={18}
              />{:else if item.id === "expenses"}<CreditCard
                size={18}
              />{:else}<ArrowDownUp size={18} />{/if}</span
          >{item.label}</button
        >
      {/each}
    </nav>
    {#if actions}<div class="footer">{@render actions()}</div>{/if}
  </aside>
  <main class="app-main">{@render children()}</main>
</div>

<style>
  .shell {
    min-height: 100vh;
    display: flex;
  }
  aside {
    width: 218px;
    flex: 0 0 218px;
    background: var(--surface);
    border-right: 1px solid var(--line);
    display: flex;
    flex-direction: column;
    padding: 24px 12px 14px;
    height: 100dvh;
    position: sticky;
    top: 0;
    overflow-y: auto;
  }
  .brand {
    font-size: 19px;
    font-weight: 700;
    letter-spacing: -0.04em;
    padding: 0 10px 38px;
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .mark {
    color: var(--accent);
    font-size: 24px;
  }
  .group {
    color: var(--muted);
    font-size: 10px;
    letter-spacing: 0.12em;
    font-weight: 700;
    padding: 0 10px 10px;
  }
  nav button {
    width: 100%;
    text-align: left;
    display: flex;
    gap: 12px;
    align-items: center;
    border: 0;
    background: transparent;
    color: var(--muted);
    font-size: 14px;
  }
  nav button.active {
    background: color-mix(in srgb, var(--accent) 24%, var(--surface));
    color: var(--text);
    font-weight: 600;
  }
  .nav-icon {
    color: var(--accent);
    font-size: 18px;
  }
  .footer {
    margin-top: auto;
    display: grid;
    gap: 4px;
    border-top: 1px solid var(--line);
    padding-top: 12px;
  }
  .footer :global(button) {
    text-align: left;
  }
  .app-main {
    min-width: 0;
    flex: 1;
    width: 100%;
  }
  .mobile-toggle,
  .scrim {
    display: none;
  }
  @media (max-width: 700px) {
    .shell {
      display: block;
      padding-top: 56px;
    }
    .mobile-toggle {
      display: block;
      position: absolute;
      top: 10px;
      left: 12px;
      z-index: 4;
    }
    aside {
      position: fixed;
      z-index: 3;
      top: 0;
      bottom: 0;
      left: 0;
      transform: translateX(-100%);
      visibility: hidden;
      transition:
        transform 0.2s,
        visibility 0.2s;
      padding-top: 64px;
    }
    aside.open {
      transform: translateX(0);
      visibility: visible;
    }
    .scrim {
      display: block;
      position: fixed;
      inset: 0;
      z-index: 2;
      width: 100%;
      height: 100%;
      background: var(--backdrop);
      border: 0;
      border-radius: 0;
    }
  }
</style>
