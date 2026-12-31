import { JSDOM } from "jsdom";

const dom = new JSDOM("<!doctype html><body></body>", { pretendToBeVisual: true });
const { window } = dom;
for (const name of ["window", "document", "HTMLElement", "Element", "Node", "MutationObserver"]) globalThis[name] = window[name] ?? window;
globalThis.IS_REACT_ACT_ENVIRONMENT = true;

let now = 0;
let timers = new Map();
let lastTimer = 0;
window.setTimeout = (run, ms = 0) => {
  timers.set(++lastTimer, { due: now + ms, run });
  return lastTimer;
};
window.clearTimeout = (id) => timers.delete(id);
function pass(ms) {
  now += ms;
  for (const [id, timer] of [...timers].sort((a, b) => a[1].due - b[1].due)) {
    if (timer.due <= now && timers.delete(id)) timer.run();
  }
}

let calls = [];
let waiting = [];
let clipboard = "";
window.__TAURI_INTERNALS__ = {
  invoke(command, args) {
    if (command === "plugin:clipboard-manager|read_text") {
      calls.push(["read_clipboard", {}]);
      return Promise.resolve(clipboard);
    }
    calls.push([command, args]);
    return new Promise((resolve, reject) => waiting.push({ resolve, reject }));
  },
};

const { act, createElement } = await import("react");
const { createRoot } = await import("react-dom/client");
const { default: userEvent } = await import("@testing-library/user-event");
const { ItemForm } = await import("./.build/ItemForm.mjs");

const IDS = { "form-name": "name", "form-text": "text", "form-url": "url", "form-keyword": "keyword", "form-sensitive": "sensitive", "form-open-in": "open_in" };
const byId = (id) => document.getElementById(id);
const value = (id) => byId(id)?.value ?? null;
const button = (...names) => [...document.querySelectorAll("button")].find((b) => names.includes(b.textContent));

function focus() {
  const at = document.activeElement;
  if (at === document.body) return "none";
  return IDS[at.id] ?? (at.className === "link-btn" ? "peek" : "kind");
}

function masked(el) {
  return el.style.WebkitTextSecurity === "disc" ? el.value.replace(/[^\n]/g, "•") : el.value;
}

function visible(node, out = []) {
  for (const child of node.childNodes) {
    if (child.nodeType === 3) out.push(child.data);
    else if (child.tagName === "INPUT" && child.type !== "checkbox") out.push(child.value || child.placeholder);
    else if (child.tagName !== "TEXTAREA") visible(child, out);
  }
  return out;
}

export async function play({ create, item, clipboard: held, ops }) {
  now = 0;
  timers = new Map();
  calls = [];
  waiting = [];
  clipboard = held;
  let error = "";
  let raised = "";
  let errorTimer;
  let closed = "";
  const root = createRoot(document.body.appendChild(document.createElement("main")));
  const close = (why) => () => (closed ||= why);
  // App.tsx shows an error for six seconds.
  const onError = (why) => {
    error = raised = why;
    window.clearTimeout(errorTimer);
    errorTimer = window.setTimeout(() => (error = ""), 6000);
  };
  const user = userEvent.setup({ document, delay: null });
  await act(async () => root.render(createElement(ItemForm, { initial: item, presetKind: create, onDone: close("done"), onCancel: close("cancel"), onError })));

  const select = ({ from, to }) => {
    const at = document.activeElement;
    if (!["name", "text", "url", "keyword"].includes(focus())) return false;
    const n = at.value.length;
    const [a, b] = [Math.min(from, n), Math.min(to, n)];
    at.setSelectionRange(Math.min(a, b), Math.max(a, b));
    return true;
  };
  const press = (key, mod) => user.keyboard(mod ? `{${mod}>}{${key}}{/${mod}}` : `{${key}}`);
  const does = {
    click({ on }) {
      const label = on.endsWith(" label") && document.querySelector(`label[for=form-${on.slice(0, -6)}]`);
      const target = { snippet: () => button("Snippet"), quicklink: () => button("Quicklink"), peek: () => button("Peek", "Hide"), title: () => document.querySelector(".form-title") };
      const el = label || (target[on] ? target[on]() : byId(`form-${on}`));
      return el && user.click(el);
    },
    choose: ({ choice }) => byId("form-open-in") && user.selectOptions(byId("form-open-in"), byId("form-open-in").options[choice]),
    type: (op) => select(op) && user.keyboard(op.text.replace(/[[{]/g, "$&$&")),
    erase: (op) => select(op) && press(op.key),
    newline: (op) => focus() === "text" && select(op) && press("Enter"),
    paste: (op) => select(op) && user.paste(op.text),
    async tab({ back }) {
      await user.tab({ shift: back });
      if (focus() === "none") await user.tab({ shift: back });
    },
    space: () => ["kind", "peek", "sensitive"].includes(focus()) && user.keyboard(" "),
    save: ({ mod }) => press("Enter", mod),
    delete: ({ key }) => item && press(key, "Meta"),
    escape: () => press("Escape"),
    wait: ({ ms }) => pass(ms),
    clipboard: ({ text }) => void (clipboard = text),
    reply({ error: why }) {
      const call = waiting.shift();
      if (why) call?.reject(why);
      else call?.resolve();
    },
  };
  const look = () => {
    const text = byId("form-text");
    const seen = {
      closed, calls, focus: focus(), error, raised,
      kind: text ? "snippet" : "quicklink",
      name: value("form-name"), keyword: value("form-keyword"), text: value("form-text"), url: value("form-url"), open_in: value("form-open-in"),
      sensitive: byId("form-sensitive")?.checked ?? null,
      seen: visible(document.querySelector("main")).join(""),
      area: text && (masked(text) || text.placeholder),
    };
    calls = [];
    raised = "";
    return seen;
  };

  const steps = [look()];
  for (const op of ops) {
    if (closed) break;
    await act(async () => does[op.op](op));
    steps.push(look());
  }
  await act(async () => root.unmount());
  document.body.replaceChildren();
  return steps;
}
