/*
 * BOT chat widget. Embed with:
 *   <script src="https://YOUR-API/widget.js" data-bot="pk_..." async></script>
 *
 * Open it from your own buttons with a `data-bot-open` attribute (<button data-bot-open>Chat with us</button>)
 * or from script with window.BotWidget.open() / .close().
 *
 * Talks straight to the BOT API with the bot's public key. Visitors are anonymous: a random visitor id
 * kept in localStorage lets them continue their own conversation, nothing more.
 */
(() => {
  "use strict";

  const script = document.currentScript;
  const publicKey = script && script.dataset.bot;
  if (!publicKey) {
    console.warn("[bot-widget] Missing data-bot attribute with the bot's public key.");
    return;
  }
  window.__botWidgets = window.__botWidgets || {};
  if (window.__botWidgets[publicKey]) return; // loaded twice on the same page
  window.__botWidgets[publicKey] = true;

  const API = `${new URL(script.src).origin}/api/v1/widget/${encodeURIComponent(publicKey)}`;
  const STORE = { visitor: "bot-widget:visitor", conversation: `bot-widget:conversation:${publicKey}` };

  // ---------- storage (may be blocked: private mode, strict cookie settings) ----------

  const memory = {};
  const store = {
    get(key) {
      try {
        return window.localStorage.getItem(key);
      } catch {
        return memory[key] ?? null;
      }
    },
    set(key, value) {
      try {
        if (value === null) window.localStorage.removeItem(key);
        else window.localStorage.setItem(key, value);
      } catch {
        memory[key] = value;
      }
    },
  };

  function visitorId() {
    let id = store.get(STORE.visitor);
    if (!id || !/^[A-Za-z0-9_-]{16,64}$/.test(id)) {
      id = crypto.randomUUID ? crypto.randomUUID() : [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
      store.set(STORE.visitor, id);
    }
    return id;
  }

  // ---------- helpers ----------

  function el(tag, attrs = {}, children = []) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (key === "text") node.textContent = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value);
    }
    for (const child of children) node.append(child);
    return node;
  }

  function svg(path) {
    const wrap = document.createElement("span");
    wrap.className = "icon";
    // Static, trusted markup only.
    wrap.innerHTML = `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
    return wrap;
  }
  const ICONS = {
    chat: '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>',
    close: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    reset: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
  };

  function readableOn(hex) {
    const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex || "");
    if (!m) return "#ffffff";
    const [r, g, b] = m.slice(1).map((h) => {
      const c = parseInt(h, 16) / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.45 ? "#111111" : "#ffffff";
  }

  /** Plain text with http(s) links made clickable. Never parses HTML. */
  function renderText(node, text) {
    node.textContent = "";
    const pattern = /https?:\/\/[^\s<>"')\]]+/g;
    let last = 0;
    for (const match of text.matchAll(pattern)) {
      node.append(text.slice(last, match.index));
      node.append(el("a", { href: match[0], target: "_blank", rel: "noopener noreferrer nofollow", text: match[0] }));
      last = match.index + match[0].length;
    }
    node.append(text.slice(last));
  }

  async function api(path, init = {}) {
    const res = await fetch(`${API}${path}`, init);
    if (!res.ok) {
      let detail = "Something went wrong. Please try again.";
      try {
        const body = await res.json();
        if (typeof body.detail === "string") detail = body.detail;
      } catch {}
      const error = new Error(detail);
      error.status = res.status;
      throw error;
    }
    return res;
  }

  // ---------- styles ----------

  const CSS = `
    :host { all: initial; }
    * { box-sizing: border-box; }
    .root { position: fixed; bottom: 20px; z-index: 2147483000; font: 14px/1.45 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #111; }
    .root.right { right: 20px; } .root.left { left: 20px; }
    .icon { display: inline-flex; }
    button { font: inherit; cursor: pointer; border: 0; background: none; color: inherit; }
    button:focus-visible, textarea:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
    .launcher { width: 56px; height: 56px; border-radius: 50%; display: grid; place-items: center; background: var(--accent); color: var(--on-accent); box-shadow: 0 8px 24px rgba(0,0,0,.18); transition: transform .15s; }
    .launcher:hover { transform: scale(1.05); }
    .panel { position: absolute; bottom: 72px; width: 370px; height: min(600px, calc(100vh - 110px)); display: none; flex-direction: column; overflow: hidden; background: #fff; border-radius: 16px; box-shadow: 0 16px 48px rgba(0,0,0,.18); border: 1px solid rgba(0,0,0,.08); }
    .root.right .panel { right: 0; } .root.left .panel { left: 0; }
    .root.open .panel { display: flex; }
    .header { display: flex; align-items: center; gap: 10px; padding: 14px 12px 14px 16px; background: var(--accent); color: var(--on-accent); }
    .avatar { width: 34px; height: 34px; border-radius: 50%; flex: none; object-fit: cover; background: rgba(255,255,255,.2); display: grid; place-items: center; font-weight: 600; }
    .title { flex: 1; min-width: 0; }
    .name { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .sub { font-size: 12px; opacity: .85; }
    .header button { width: 32px; height: 32px; border-radius: 8px; display: grid; place-items: center; opacity: .9; }
    .header button:hover { background: rgba(255,255,255,.15); opacity: 1; }
    .log { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 8px; background: #fafafa; }
    .msg { max-width: 85%; padding: 9px 12px; border-radius: 14px; white-space: pre-wrap; overflow-wrap: anywhere; }
    .msg a { color: inherit; text-decoration: underline; }
    .bot { align-self: flex-start; background: #fff; border: 1px solid rgba(0,0,0,.08); border-bottom-left-radius: 4px; }
    .user { align-self: flex-end; background: var(--accent); color: var(--on-accent); border-bottom-right-radius: 4px; }
    .error { align-self: center; max-width: 95%; font-size: 13px; color: #b42318; background: #fef3f2; border: 1px solid #fecdca; }
    .status { align-self: flex-start; font-size: 12px; color: #666; padding: 0 4px; }
    .typing { display: inline-flex; gap: 4px; padding: 12px 14px; }
    .typing i { width: 6px; height: 6px; border-radius: 50%; background: #999; animation: blink 1.2s infinite; }
    .typing i:nth-child(2) { animation-delay: .2s; } .typing i:nth-child(3) { animation-delay: .4s; }
    @keyframes blink { 0%, 80%, 100% { opacity: .3; } 40% { opacity: 1; } }
    form { display: flex; align-items: flex-end; gap: 8px; padding: 10px; border-top: 1px solid rgba(0,0,0,.08); background: #fff; }
    textarea { flex: 1; resize: none; border: 1px solid rgba(0,0,0,.15); border-radius: 10px; padding: 9px 11px; font: inherit; color: inherit; max-height: 120px; min-height: 40px; background: #fff; }
    .send { width: 40px; height: 40px; border-radius: 10px; display: grid; place-items: center; background: var(--accent); color: var(--on-accent); }
    .send:disabled { opacity: .4; cursor: default; }
    @media (max-width: 480px) {
      .root { bottom: 16px; } .root.right { right: 16px; } .root.left { left: 16px; }
      .root.open .panel { position: fixed; inset: 0; width: auto; height: auto; border-radius: 0; border: 0; }
      .root.open .launcher { display: none; }
    }
    @media (prefers-reduced-motion: reduce) { .launcher, .typing i { transition: none; animation: none; } }
  `;

  // ---------- widget ----------

  async function start() {
    let config;
    try {
      config = await (await api("/config")).json();
    } catch (error) {
      console.warn(`[bot-widget] ${error.message}`);
      return;
    }
    if (!config.active) return;

    const host = el("div", { "data-bot-widget": "" });
    const shadow = host.attachShadow({ mode: "open" });
    shadow.append(el("style", { text: CSS }));
    document.body.append(host);

    const root = el("div", { class: `root ${config.position === "bottom-left" ? "left" : "right"}` });
    root.style.setProperty("--accent", config.primary_color);
    root.style.setProperty("--on-accent", readableOn(config.primary_color));

    const avatar = config.avatar_url
      ? el("img", { class: "avatar", src: config.avatar_url, alt: "" })
      : el("span", { class: "avatar", text: (config.display_name[0] || "?").toUpperCase(), "aria-hidden": "true" });
    const log = el("div", { class: "log", role: "log", "aria-live": "polite" });
    const input = el("textarea", { rows: "1", placeholder: "Type a message…", "aria-label": "Message", maxlength: "4000" });
    const send = el("button", { class: "send", type: "submit", "aria-label": "Send" }, [svg(ICONS.send)]);
    const form = el("form", {}, [input, send]);
    const panel = el("div", { class: "panel", role: "dialog", "aria-label": `Chat with ${config.display_name}` }, [
      el("div", { class: "header" }, [
        avatar,
        el("div", { class: "title" }, [
          el("div", { class: "name", text: config.display_name }),
          el("div", { class: "sub", text: "Typically replies instantly" }),
        ]),
        el("button", { type: "button", "aria-label": "Start a new conversation", title: "New conversation", onclick: reset }, [svg(ICONS.reset)]),
        el("button", { type: "button", "aria-label": "Close chat", onclick: () => toggle(false) }, [svg(ICONS.close)]),
      ]),
      log,
      form,
    ]);
    const launcher = el("button", { class: "launcher", type: "button", "aria-label": `Chat with ${config.display_name}`, "aria-expanded": "false", onclick: () => toggle() }, [svg(ICONS.chat)]);
    root.append(panel, launcher);
    shadow.append(root);

    let loaded = false;
    let busy = false;

    function add(kind, text) {
      const node = el("div", { class: `msg ${kind}` });
      renderText(node, text);
      log.append(node);
      log.scrollTop = log.scrollHeight;
      return node;
    }

    function welcome() {
      log.textContent = "";
      if (config.welcome_message) add("bot", config.welcome_message);
    }

    async function loadHistory() {
      welcome();
      const conversation = store.get(STORE.conversation);
      if (!conversation) return;
      try {
        const res = await api(`/conversations/${conversation}/messages`, { headers: { "X-Visitor-Id": visitorId() } });
        for (const message of await res.json()) add(message.role === "user" ? "user" : "bot", message.content);
      } catch {
        store.set(STORE.conversation, null); // expired or not ours: start fresh
      }
    }

    function toggle(open = !root.classList.contains("open")) {
      root.classList.toggle("open", open);
      launcher.setAttribute("aria-expanded", String(open));
      if (open) {
        if (!loaded) {
          loaded = true;
          loadHistory();
        }
        setTimeout(() => input.focus(), 0);
      } else {
        launcher.focus();
      }
    }

    function reset() {
      if (busy) return;
      store.set(STORE.conversation, null);
      welcome();
      input.focus();
    }

    async function ask(text) {
      busy = true;
      send.disabled = true;
      add("user", text);
      const typing = el("div", { class: "msg bot typing", "aria-label": "Typing" }, [el("i"), el("i"), el("i")]);
      log.append(typing);
      log.scrollTop = log.scrollHeight;
      let reply = null;
      let replyText = "";
      let status = null;

      try {
        const res = await api("/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message: text, conversation_id: store.get(STORE.conversation), visitor_id: visitorId() }),
        });
        const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
        let buffer = "";
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += value;
          let split;
          while ((split = buffer.indexOf("\n\n")) !== -1) {
            const raw = buffer.slice(0, split);
            buffer = buffer.slice(split + 2);
            let event = "message";
            let data = "";
            for (const line of raw.split("\n")) {
              if (line.startsWith("event: ")) event = line.slice(7);
              else if (line.startsWith("data: ")) data += line.slice(6);
            }
            const payload = data ? JSON.parse(data) : {};
            if (event === "start") {
              store.set(STORE.conversation, payload.conversation_id);
            } else if (event === "tool_call") {
              if (!status) status = el("div", { class: "status" });
              status.textContent = "Looking that up…";
              log.insertBefore(status, typing);
            } else if (event === "delta") {
              typing.remove();
              status?.remove();
              if (!reply) reply = add("bot", "");
              replyText += payload.text;
              renderText(reply, replyText);
              log.scrollTop = log.scrollHeight;
            } else if (event === "error") {
              throw new Error(payload.error || "Something went wrong. Please try again.");
            }
          }
        }
        if (!reply) add("bot", "Sorry, I don't have an answer for that.");
      } catch (error) {
        add("error", error.status === 404 ? "This conversation has ended. Starting a new one." : error.message);
        if (error.status === 404) store.set(STORE.conversation, null);
      } finally {
        typing.remove();
        status?.remove();
        busy = false;
        send.disabled = false;
        input.focus();
      }
    }

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const text = input.value.trim();
      if (!text || busy) return;
      input.value = "";
      input.style.height = "";
      ask(text);
    });
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        form.requestSubmit();
      }
    });
    input.addEventListener("input", () => {
      input.style.height = "";
      input.style.height = `${Math.min(input.scrollHeight, 120)}px`;
    });
    root.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && root.classList.contains("open")) toggle(false);
    });

    // Let the host page open the chat from its own buttons and scripts.
    document.addEventListener("click", (event) => {
      const trigger = event.target instanceof Element && event.target.closest("[data-bot-open]");
      if (trigger) {
        event.preventDefault();
        toggle(true);
      }
    });
    window.BotWidget = { open: () => toggle(true), close: () => toggle(false) };
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
