import FakeTimers from "@sinonjs/fake-timers";
import { JSDOM } from "jsdom";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");

const { window } = new JSDOM("<!doctype html><div id=root></div>", { url: "http://localhost/" });
globalThis.window = window;
globalThis.document = window.document;
window.Element.prototype.scrollIntoView = () => {};
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const React = require("react");
const { createRoot } = require("react-dom/client");

const original = new Function(
  "require", "module", "window", "document", "navigator", "localStorage", "crypto", "console", "requestAnimationFrame", read(".build/app.cjs"),
);

// The commands whose Rust side hides the window before it does its work.
const rust = read("../../../../desktop/src-tauri/src/commands.rs").split("#[tauri::command]").slice(1).map((f) => f.slice(0, f.indexOf("\n}\n")));
export const HIDES = new Set(
  rust.filter((f) => /\.hide\(\)|run_system\(|hide_and_paste\(|actions::execute_quicklink\(/.test(f)).map((f) => /fn (\w+)/.exec(f)[1]),
);
HIDES.delete("execute_clipboard");
for (const name of ["execute_app", "open_file", "reveal_file", "copy_file_path", "copy_file_image", "execute_quicklink", "system_restart"])
  if (!HIDES.has(name)) throw new Error(`${name} does not hide the window any more`);

const clock = { time: 0 };
const nativeSort = Array.prototype.sort;

// macOS sorts with another algorithm. A result is the same there when every pair is in order and equal ones kept their places.
export const sorting = { ambiguous: false };
Array.prototype.sort = function (compare) {
  const scored = compare && this.length > 1 && this[0]?.item && typeof this[0].score === "number";
  const before = scored && new Map(this.map((x, i) => [x, i]));
  nativeSort.call(this, compare);
  if (!scored) return this;
  for (let i = 0; i < this.length; i++)
    for (let j = i + 1; j < this.length; j++) {
      const order = compare(this[i], this[j]);
      const close = Math.abs(Math.abs(this[i].score - this[j].score) - 0.02) < 1e-9;
      if (order > 0 || close || (order === 0 && before.get(this[i]) > before.get(this[j]))) {
        sorting.ambiguous = true;
        return this;
      }
    }
  return this;
};

const text = (node) => node?.textContent ?? "";
const fiberOf = (node) => node[Object.keys(node).find((key) => key.startsWith("__reactFiber$"))];
const all = (root, selector) => [...root.querySelectorAll(selector)];

export class Old {
  constructor({ now, recents, record }) {
    this.timers = FakeTimers.install({ now, toFake: ["setTimeout", "clearTimeout", "setInterval", "clearInterval", "Date", "performance"] });
    for (const name of ["setTimeout", "clearTimeout", "setInterval", "clearInterval"]) window[name] = globalThis[name];
    this.record = record;
    this.listeners = new Map();
    this.callbacks = new Map();
    this.sessions = 0;
    this.answers = [];
    this.asked = [];
    this.icons = new Map();
    window.localStorage.clear();
    window.localStorage.setItem("smallcast.recents", JSON.stringify(recents));
    window.prompt = (question) => {
      this.asked.push(question);
      return this.answers.shift() ?? null;
    };
    window.__TAURI_INTERNALS__ = {
      transformCallback: (callback) => {
        this.callbacks.set(this.callbacks.size, callback);
        return this.callbacks.size - 1;
      },
      invoke: (command, args) => this.invoke(command, args),
    };
    window.__TAURI_EVENT_PLUGIN_INTERNALS__ = { unregisterListener: (event) => this.listeners.delete(event) };
    const navigator = { clipboard: { writeText: (value) => this.invoke("write_text", { value }) } };
    const crypto = { randomUUID: () => `session-${this.sessions++}` };
    const module = { exports: {} };
    const frame = (callback) => setTimeout(() => callback(performance.now()), 16);
    original(require, module, window, document, navigator, window.localStorage, crypto, { log() {} }, frame);
    this.App = module.exports.default;
  }

  async mount() {
    this.root = createRoot(document.getElementById("root"));
    await this.act(() => this.root.render(React.createElement(this.App)));
    let fiber = fiberOf(document.querySelector(".palette"));
    while (!fiber.memoizedProps?.refresh) fiber = fiber.return;
    this.refresh = fiber.memoizedProps.refresh;
  }

  async unmount() {
    await this.act(() => this.root.unmount());
    this.timers.uninstall();
  }

  act(work) {
    return React.act(async () => {
      await work();
    });
  }

  invoke(command, args) {
    if (command === "plugin:event|listen") {
      this.listeners.set(args.event, args.handler);
      return Promise.resolve(args.handler);
    }
    if (command === "plugin:event|unlisten") return Promise.resolve();
    if (command === "get_app_icon" || command === "file_thumbnail") return Promise.resolve(`${command}:${args.path}`);
    return new Promise((resolve, reject) => this.record({ command, args, resolve, reject, direct: /[ .](execute|handleKey) [[(]/.test(new Error().stack) }));
  }

  emit(event) {
    this.callbacks.get(this.listeners.get(event))({ event, id: 0, payload: null });
  }

  wait(ms) {
    return this.act(() => this.timers.tickAsync(ms));
  }

  get field() {
    return document.querySelector(".search input");
  }

  type(value, field = this.field) {
    const set = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(field), "value").set;
    return this.act(() => {
      set.call(field, value);
      field.dispatchEvent(new window.Event("input", { bubbles: true }));
    });
  }

  key(key, mods = {}, target = this.field ?? document.querySelector(".palette")) {
    const { ctrl: ctrlKey, meta: metaKey, alt: altKey, shift: shiftKey } = mods;
    return this.act(() => {
      target.dispatchEvent(new window.KeyboardEvent("keydown", { key, ctrlKey, metaKey, altKey, shiftKey, bubbles: true, cancelable: true }));
    });
  }

  mouse(type, target, more = {}) {
    return this.act(() => {
      target.dispatchEvent(new window.MouseEvent(type, { bubbles: true, cancelable: true, ...more }));
    });
  }

  rowAt(row) {
    return document.querySelectorAll(".results .row")[row];
  }

  async point(row) {
    await this.mouse("mousemove", this.rowAt(row));
    await this.mouse("mouseover", this.rowAt(row));
  }

  async click(target) {
    await this.mouse("mousedown", target);
    await this.mouse("click", target);
  }

  recents() {
    return Object.entries(JSON.parse(window.localStorage.getItem("smallcast.recents")));
  }

  view() {
    const form = document.querySelector(".form");
    if (form) {
      if (text(form.querySelector(".form-title")) === "New item") return ["create", text(form.querySelector(".tab-switch .active")).toLowerCase()];
      return ["edit", form.querySelector("#form-name").value, form.querySelector("#form-text, #form-url").value];
    }
    const screens = { "prefs-inline": "preferences", "analytics-inline": "analytics", "help-inline": "help" };
    const name = Object.keys(screens).find((c) => document.querySelector(`.${c}`));
    return [name ? screens[name] : "palette"];
  }

  icon(row) {
    const box = row.querySelector(".row-icon");
    const src = box.querySelector("img")?.getAttribute("src");
    if (src) return [src.startsWith("get_app_icon") ? "app" : "picture", src.slice(src.indexOf(":") + 1)];
    if (box.className === "row-icon") return ["file"];
    return box.className.replace("row-icon ", "").split(" ");
  }

  row(row) {
    const mark = row.querySelector(".kind-icon svg");
    return {
      title: text(row.querySelector(".row-name")),
      subtitle: text(row.querySelector(".row-sub")),
      badge: mark?.getAttribute("aria-label") ?? text(row.querySelector(".kind-badge")),
      keyword: text(row.querySelector(".keyword")),
      mark: mark?.lastElementChild.parentElement.innerHTML.replace(/<title>.*?<\/title>/, ""),
      icon: this.icon(row),
    };
  }

  see() {
    const view = this.view();
    const error = text(document.querySelector(".error-banner-text"));
    if (view[0] !== "palette") return { view, error };
    const rows = all(document, ".results .row");
    const hints = all(document, ".footer > *");
    const middle = hints.findIndex((h) => h.className === "footer-spacer");
    const pane = document.querySelector(".preview-pane");
    return {
      view,
      error,
      query: this.field.value,
      rows: rows.map((r) => this.row(r)),
      keys: rows.map((r) => fiberOf(r).return.key ?? fiberOf(r).return.return.key),
      selected: rows.findIndex((r) => r.classList.contains("active")),
      label: text(document.querySelector(".filter-chip")).replace(" ✕", ""),
      placeholder: this.field.placeholder,
      message: text(document.querySelector(".toast")).replace("✓ ", ""),
      question: text(document.querySelector(".confirm-banner")),
      menu: !!document.querySelector(".ctx-menu"),
      empty: all(document, ".empty > *").map(text),
      footer: [hints.slice(0, middle).map(text), hints.slice(middle + 1).map(text)],
      preview: pane && all(pane, ".preview-name, .preview-sub, .skill-description, .preview-empty").map(text),
    };
  }
}
