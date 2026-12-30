import assert from "node:assert/strict";
import { Original, START, advance } from "./original.mjs";

const LOGIN = new Set(["enable", "disable"]);
const HIDDEN = new Set(["get_settings", "get_backup_settings"]);
export const FIELDS = { "Screenshot folders": "set_screenshot_dirs", "Remote URL": "set_backup_remote", Branch: "set_backup_branch" };

const trimmed = {
  "Screenshot folders": (s) => s.split(",").map((d) => d.trim()).filter(Boolean).join(", "),
  "Remote URL": (s) => s.trim(),
  Branch: (s) => s.trim() || "main",
};
/** Says more in the native app: it installs what it finds. */
const RENAMED = { "Check for updates on launch": "Update automatically" };
/** Decided in docs/adr/0003: the settings of the removed lists, each with its title, help and switch, and the section of the repositories. */
const REMOVED = ["Show Vite ports inline", "Show Docker containers inline"];
const REMOVED_SECTION = ["GITHUB", "BACKUP (GIT)"];
/** Only on the native screen: the old app took its colours from files. It stands ahead of the row for updates. */
const ADDED = [["text", "Theme", ""], ["text", "System follows the light or dark look of macOS. Light and Dark stay that way. Blood is always dark, with red.", ""], ["button", "System", "", true, ""], ["button", "Light", "", true, ""], ["button", "Dark", "", true, ""], ["button", "Blood", "", true, ""]];

/** The old screen as the native one draws it: the same words in capitals, a switch ahead of its title, one row renamed, one added, and without what was removed. */
export function drawn(screen) {
  const out = [];
  for (const [what, name, ...rest] of screen) {
    const before = out.at(-1);
    if (what === "section") out.push(["text", name.toUpperCase(), ""]);
    else if (name === "esc to close") out.push(["button", name, "", true, ""]);
    else if (what === "text" && /^\d\. /.test(name)) before[1] += `\n${name}`;
    else if (what === "text") out.push([what, name, rest[0] === "badge-clipboard" ? "warning" : rest[0]]);
    else if (what === "line") out.push(["text", name, ""], ["text", rest[0], ""]);
    else if (what === "field") out.push([what, rest[1] || name, rest[0]]);
    else if (what === "button") out.push([what, name, rest[0], rest[1], rest[1] ? rest[2] : ""]);
    else out.splice(out.findLastIndex((t) => t[1] === name), 0, [what, name, ...rest]);
  }
  if (out.length) {
    for (const title of REMOVED) {
      const at = out.findIndex((t) => t[0] === "switch" && t[1] === title);
      assert.deepEqual(out.splice(at, 3).map((t) => t[0]), ["switch", "text", "text"]);
    }
    const [from, to] = REMOVED_SECTION.map((title) => out.findIndex((t) => t[1] === title));
    assert.ok(from >= 0 && to > from);
    out.splice(from, to - from);
  }
  for (const [title, ours] of Object.entries(RENAMED)) {
    const at = out.findIndex((t) => t[0] === "switch" && t[1] === title);
    if (at >= 0) {
      [out[at][1], out[at + 1][1]] = [ours, ours];
      out.splice(at, 0, ...structuredClone(ADDED));
    }
  }
  return out;
}

export const groupOf = (call) => (call.name.startsWith("set_backup") ? "backup" : "settings");
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

/** Does each thing to the original at once and notes it for the native screen to replay. */
export class Session {
  changes = { settings: 0, backup: 0 };
  steps = [];
  seen = [];
  typing = null;
  #reported = 0;

  constructor(config) {
    this.config = structuredClone(config);
    this.old = new Original((call) => this.#arrived(call));
  }

  // What the back end would hold: it carries the calls out in order, and a failed one changes nothing.
  value(name, except) {
    const { backup } = this.config;
    const from = {
      set_screenshot_dirs: this.config.screenshot_dirs,
      set_backup_remote: backup.remote, set_backup_branch: backup.branch,
      set_backup_enabled: backup.enabled, set_backup_include_analytics: backup.include_analytics,
    };
    const last = this.old.calls.findLast((c) => c.name === name && c !== except && !c.failed);
    return last ? last.args : name in from ? from[name] : this.config[name.slice(4)];
  }

  stored() {
    const v = (name) => this.value(name);
    const out = Object.fromEntries(Object.keys(this.config).filter((k) => k !== "backup").map((k) => [k, v(`set_${k}`)]));
    out.backup = { remote: v("set_backup_remote"), branch: v("set_backup_branch"), enabled: v("set_backup_enabled"), include_analytics: v("set_backup_include_analytics") };
    return structuredClone(out);
  }

  #arrived(call) {
    if (call.name === "get_settings") call.now = { ...this.stored(), github_repos: [] };
    if (call.name === "get_backup_settings") call.now = { ...this.stored().backup, auto_interval_min: 10 };
    // Fixed: the remote is saved without the spaces around it, and leaving a field that changed nothing saves nothing.
    if (call.name === "set_backup_remote") call.args = call.args.trim();
    if (Object.values(FIELDS).includes(call.name) && same(this.value(call.name, call), call.args)) {
      call.unneeded = true;
      call.now = null;
    }
    if (call.name === "execute_app") call.now = null;
    if (call.name.startsWith("set_")) call.mark = ++this.changes[groupOf(call)];
    if (call.unneeded || HIDDEN.has(call.name)) return;
    call.nth = this.old.calls.filter((c) => c !== call && c.name === call.name && !c.unneeded).length;
    call.pending = !["error", "close", "confirm", "execute_app"].includes(call.name);
  }

  pending(...names) {
    return this.old.calls.filter((c) => c.pending && (!names.length || names.includes(c.name)));
  }

  calls() {
    return this.old.calls.filter((c) => !c.unneeded && !HIDDEN.has(c.name));
  }

  /** `native` is null where only the old screen has something to do. */
  async step(native, old) {
    if (old) await old();
    if (this.old.root) await this.old.render();
    if (!native) return;
    this.steps.push({ ...native, now: Date.now() });
    const calls = this.calls();
    this.seen.push({ calls: calls.slice(this.#reported).map((c) => [c.name, c.args]), screen: this.old.screen() && this.#expected() });
    this.#reported = calls.length;
  }

  // The old screen with its waiting changes shown at once and its fields as they were saved: the fixes that touch every session.
  #expected() {
    const login = this.pending(...LOGIN).at(-1);
    const out = this.old.screen().map((t) => {
      if (login && t[0] === "switch" && t[1] === "Launch at login") return [...t.slice(0, 2), login.name === "enable"];
      // Fixed: pressing Connect leaves the address field first, so it is there as soon as an address is.
      if (t[0] === "button" && t[1] === "Connect" && this.typing === "Remote URL") return [...t.slice(0, 3), !!this.old.find("Remote URL").value.trim(), t[4]];
      if (t[0] === "field" && t[1] in trimmed && t[1] !== this.typing) return [t[0], t[1], trimmed[t[1]](t[2]), t[3]];
      return t;
    });
    return drawn(out);
  }

  /** The old screen shows nothing until it knows whether the app starts at login, so that is answered along with the opening. */
  async open(login) {
    this.typing = null;
    this.steps.push({ do: "open", config: this.stored(), now: Date.now() });
    this.seen.push({ calls: [], screen: null });
    await this.old.mount();
    if (login !== undefined) await this.answer(this.pending("is_enabled").at(-1), login);
  }

  async press(label, row) {
    this.typing = null;
    await this.step({ do: "press", label: RENAMED[label] ?? label, row: row ?? "" }, () => this.old.press(label, row));
  }

  async type(label, text) {
    this.typing = label;
    await this.step({ do: "type", label: this.old.find(label).placeholder || label, text }, () => this.old.type(label, text));
  }

  async leave() {
    this.typing = null;
    await this.step({ do: "leave" }, () => this.old.blur());
  }

  async close() {
    this.typing = null;
    await this.step({ do: "close" }, () => this.old.key("Escape"));
  }

  async answer(call, value, reply = value) {
    call.pending = false;
    await this.step({ do: "answer", name: call.name, nth: call.nth, value }, () => this.old.do(() => call.resolve(reply)));
  }

  async fail(call, why) {
    call.pending = false;
    call.failed = true;
    if (call.mark) this.changes[groupOf(call)] += 1;
    await this.step({ do: "answer", name: call.name, nth: call.nth, why }, () => this.old.do(() => call.reject(why)));
  }

  /** The question is answered inside the click, as a browser does; a special case shows what the app really does. */
  async forcePush(yes) {
    this.old.confirm = () => yes;
    const asked = this.calls().filter((c) => c.name === "confirm").length;
    this.typing = null;
    await this.old.press("Force push");
    await this.old.render();
    const calls = this.calls().slice(this.#reported);
    this.#reported += calls.length;
    const seen = calls.map((c) => [c.name, c.args]);
    const cut = seen.findIndex((c) => c[0] === "confirm") + 1;
    this.steps.push({ do: "press", label: "Force push", row: "", now: Date.now() }, { do: "answer", name: "confirm", nth: asked, value: yes, now: Date.now() });
    this.seen.push({ calls: seen.slice(0, cut), screen: null }, { calls: seen.slice(cut), screen: this.#expected() });
  }

  /** A step only the native screen takes, because only it has asked for something. */
  native(step) {
    this.steps.push({ ...step, now: Date.now() });
    this.seen.push({ calls: [], screen: null });
  }

  wait(ms) {
    advance(ms);
  }
}

export { START };
