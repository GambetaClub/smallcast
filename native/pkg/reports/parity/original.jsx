import { act } from "react";
import { createRoot } from "react-dom/client";
import { Analytics } from "../../../../desktop/src/components/Analytics";
import { Help } from "../../../../desktop/src/components/Help";

const SCREENS = { help: Help, analytics: Analytics };

export function player(window, clock) {
  return async (session) => {
    const { document } = window;
    const place = document.body.appendChild(document.createElement("div"));
    const calls = [];
    const shots = [];
    const started = clock.now;
    let running = 0;
    let most = 0;
    const record = (call, what = "") => calls.push([clock.now - started, call, what]);
    window.__TAURI_INTERNALS__ = {
      invoke(call) {
        if (call === "plugin:dialog|confirm") return new Promise(() => {});
        record(call);
        const replies = session.replies[call];
        const { delay, ok, error } = replies[(clock.now - started) % replies.length];
        most = Math.max(most, ++running);
        return new Promise((resolve, reject) =>
          window.setTimeout(() => {
            running--;
            error === undefined ? resolve(ok ?? null) : reject(error);
          }, delay),
        );
      },
    };
    window.navigator.clipboard = { writeText: async (text) => record("copy", text) };
    // tauri-plugin-dialog 2.7.0 replaces window.confirm this way in src/init-iife.js.
    const tauriConfirm = async (message) => window.__TAURI_INTERNALS__.invoke("plugin:dialog|confirm", { message });
    window.confirm = (message) => {
      record("confirm", message);
      return session.confirm === "tauri" ? tauriConfirm(message) : session.confirm === "Delete";
    };

    let root = null;
    const close = () => {
      record("close");
      root.unmount();
      root = null;
    };
    const press = (what) => {
      const button = [...place.querySelectorAll("button, label")].find((b) => b.textContent === what);
      (button?.querySelector("input") ?? button)?.click();
    };
    const perform = {
      open(what) {
        const Screen = SCREENS[what];
        root = createRoot(place);
        root.render(<Screen onClose={close} onError={(why) => record("error", why)} />);
      },
      close: () => window.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Escape", cancelable: true })),
      click: press,
      clear: press,
      shot: () => shots.push(root && shot(place)),
    };
    for (const { at, do: does, what } of session.events) {
      await act(() => clock.tickAsync(started + at - clock.now));
      await act(async () => perform[does](what));
    }
    if (root) await act(async () => root.unmount());
    await act(() => clock.tickAsync(60_000));
    place.remove();
    return { calls: calls.filter(([at]) => at <= session.events.at(-1).at), shots, most };
  };
}

const SENTENCES = new Set(["help-blurb", "help-feature-desc", "help-footer"]);

function shot(place) {
  const texts = [];
  const marks = [];
  const sentences = [];
  const walk = (node) => {
    let run = "";
    const end = () => {
      if (run && SENTENCES.has(node.className)) sentences.push(texts.length);
      if (run) texts.push(run);
      run = "";
    };
    for (const child of node.childNodes) {
      if (child.nodeType === 3) {
        run += child.data;
        continue;
      }
      end();
      const name = child.className;
      if (name === "bar-fill") marks.push([parseFloat(child.style.width), ""]);
      if (name === "spark-bar") marks.push([parseFloat(child.style.height), child.title]);
      walk(child);
    }
    end();
  };
  walk(place);
  return { texts, marks, sentences };
}
