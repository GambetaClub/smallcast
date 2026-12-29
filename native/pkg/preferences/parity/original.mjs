import { mock } from "node:test";
import { JSDOM } from "jsdom";

export const START = Date.UTC(2026, 4, 4, 9);
mock.timers.enable({ apis: ["Date", "setTimeout", "setInterval"], now: START });

const dom = new JSDOM("<!doctype html><body></body>");
const { window } = dom;
Object.assign(globalThis, { window, document: window.document, localStorage: { getItem: () => null, setItem() {} }, IS_REACT_ACT_ENVIRONMENT: true });
const { Preferences, act, createElement, createRoot } = await import("./.build/original.mjs");

const NAMES = { "plugin:autostart|is_enabled": "is_enabled", "plugin:autostart|enable": "enable", "plugin:autostart|disable": "disable" };
const setText = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
const squeeze = (s) => s.replace(/\s+/g, " ").trim();

/** The unmodified screen, with every call to the back end held until `resolve` or `reject`. */
export class Original {
  calls = [];
  confirm = () => false;

  constructor(onCall) {
    this.onCall = onCall;
    this.box = document.body.appendChild(document.createElement("div"));
    window.__TAURI_INTERNALS__ = { invoke: (cmd, args = {}) => this.#invoke(cmd, args), transformCallback: () => 0 };
    globalThis.confirm = window.confirm = (question) => {
      this.#record("confirm", question);
      return this.confirm();
    };
  }

  #record(name, args = null) {
    const call = { name, args, raw: args };
    this.calls.push(call);
    this.onCall?.(call);
    return call;
  }

  #invoke(cmd, args) {
    if (cmd === "plugin:dialog|open") {
      const { title, filters, multiple } = args.options;
      if (!multiple || filters.length !== 1) throw new Error("the file dialog changed");
      return this.#hold(this.#record("choose_files", [title, ...filters[0].extensions]));
    }
    return this.#hold(this.#record(NAMES[cmd] ?? cmd, args.value ?? args.path ?? null));
  }

  #hold(call) {
    return new Promise((resolve, reject) => {
      call.resolve = resolve;
      call.reject = reject;
      if (call.now !== undefined) resolve(call.now);
    });
  }

  async mount() {
    this.root = createRoot(this.box);
    await this.render();
  }

  /** Passing a new `onClose` draws everything again, so the times shown are current. */
  render() {
    this.onError ??= (why) => this.#record("error", why);
    const screen = createElement(Preferences, { onClose: () => this.#close(), onError: this.onError });
    return act(async () => this.root.render(screen));
  }

  #close() {
    this.#record("close");
    this.closing = true;
  }

  async do(action) {
    await act(async () => action());
    if (this.closing) {
      this.closing = false;
      await act(async () => this.root.unmount());
      this.root = null;
    }
  }

  find(label, row) {
    const all = [...this.box.querySelectorAll("button, input")].filter((e) => (e.getAttribute("aria-label") ?? squeeze(e.textContent)) === label);
    return row === undefined ? all[0] : all.find((e) => squeeze(e.parentElement.firstElementChild.textContent) === row);
  }

  blur() {
    return this.do(() => document.activeElement?.blur());
  }

  async press(label, row) {
    await this.blur();
    await this.do(() => this.find(label, row).click());
  }

  async type(label, text) {
    const field = this.find(label);
    if (document.activeElement !== field) await this.do(() => field.focus());
    await this.do(() => {
      setText.call(field, text);
      field.dispatchEvent(new window.Event("input", { bubbles: true }));
    });
  }

  key(key) {
    return this.do(() => (document.activeElement ?? document.body).dispatchEvent(new window.KeyboardEvent("keydown", { key, bubbles: true, cancelable: true })));
  }

  async end() {
    if (this.root) await act(async () => this.root.unmount());
    this.box.remove();
  }

  screen() {
    return this.root ? read(this.box) : null;
  }
}

const INLINE = new Set(["SPAN", "CODE", "B", "KBD"]);

function read(box) {
  const out = [];
  let text = "";
  let color = "";
  const flush = () => {
    if (squeeze(text)) out.push(["text", squeeze(text), color]);
    text = color = "";
  };
  const visit = (node) => {
    if (node.nodeType === 3) {
      text += node.data;
      return;
    }
    const own = /^var\(--(danger|accent|badge-clipboard)\)$/.exec(node.style.color)?.[1];
    const spans = [...node.children].filter((c) => c.tagName === "SPAN");
    if (node.tagName === "BUTTON" || node.tagName === "INPUT" || node.tagName === "H2") {
      flush();
      const label = node.getAttribute("aria-label") ?? squeeze(node.textContent);
      if (node.tagName === "H2") out.push(["section", label]);
      else if (node.tagName === "INPUT") out.push(["field", label, node.value, node.placeholder]);
      else if (node.getAttribute("role") === "switch") out.push(["switch", label, node.getAttribute("aria-checked") === "true"]);
      else out.push(["button", label, ["primary", "danger"].find((c) => node.classList.contains(c)) ?? "", !node.disabled, node.title]);
    } else if (node.tagName === "LI" && node.parentElement.tagName === "UL") {
      out.push(["line", ...spans.map((s) => s.textContent)]);
    } else if (INLINE.has(node.tagName) && !node.classList.contains("topbar-hint")) {
      node.childNodes.forEach(visit);
      if (own) color = own;
    } else if (!node.querySelector(":scope > [aria-label='Show search performance pill']")) {
      flush();
      if (node.tagName === "LI") text = `${[...node.parentElement.children].indexOf(node) + 1}. `;
      node.childNodes.forEach(visit);
      if (own) color = own;
      flush();
    }
  };
  visit(box);
  return out;
}

export const advance = (ms) => mock.timers.tick(ms);
