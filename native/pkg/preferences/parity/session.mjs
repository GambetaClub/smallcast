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
/** Decided in docs/adr/0003: the settings of the removed lists, and the section of the repositories. */
const REMOVED = ["Show Vite ports inline", "Show Docker containers inline"];
const REMOVED_SECTION = "GITHUB";
const SECTIONS = ["GENERAL", "SEARCH", "PLUGINS", "RECOMMENDATIONS", "BACKUP (GIT)", "IMPORT"];
const PLACEHOLDERS = { "git@github.com:you/smallcast-backup.git": "Remote URL", "/Users/you/Desktop, /Users/you/Pictures/Screenshots": "Screenshot folders", Branch: "Branch" };
const ROWS = ["Global hotkey", "Model status", "Status", "Looking for Raycast…", "Import from JSON", "Raycast detected", "Pick export file(s)"];
const HEADINGS = { "What the model thinks you'll want now": "Likely to be wanted now", "Learned weights": "Learned weights" };
const FORGETS = { "Delete the model file. Doesn't touch your analytics log.": "Forgets what was learned. The usage log stays.", "": "" };
/** Decided: the new app explains its rows in its own words, and only the chosen one. */
const EXPLANATIONS = [
  "Start smallcast automatically", "Pings the GitHub Releases", "When off, snippets only show", "When off, quicklinks only show", "Running Vite dev servers", "Running containers appear", "Trains a small on-device model", "Where Find Screenshots looks", "These are the items most likely", "Top picks at this exact moment",
  "Each weight is what the model", "Pushes the contents of", "e.g. git@github.com", "Defaults to main.", "Off by default", "Drop in a JSON array", "Raycast's data lives in",
  "You can pick more than one",
];
/** What changes on the screen, in the words of each app. */
const WORDS = [
  [/^Press (⌘ Space) anywhere.*/, "$1"],
  [/^Trained (.+) on (\d+) events across (\d+) items\.$/, "Last training: $1, with $2 uses of $3 items."],
  [/^Not enough data yet — (\d+) events recorded so far\..*/, "Nothing learned yet: $1 uses in the log, and 20 are needed."],
  [/^Not connected\. .*/, "No repository yet."],
  [/^⚠ Diverged: (\d+) ahead \/ (\d+) behind\..*/, "⚠ This Mac has $1 new commit(s) and the remote $2. Pull joins them. Force push keeps only those of this Mac."],
  [/^Most-executed items so far: /, "Used most among these: "],
  [/^Force-push will OVERWRITE .*/, "This replaces everything in the remote repository with the data of this Mac. What other Macs pushed there is lost. Go on?"],
];
const worded = (text) => WORDS.reduce((said, [old, ours]) => said.replace(old, ours), text);

/** The old screen as the rows of the native one: each row, then what it shows and its buttons. */
export function drawn(screen) {
  const out = [];
  let section = "";
  const switches = screen.filter((t) => t[0] === "switch").map((t) => t[1]);
  let store;
  for (const [what, name, ...rest] of screen) {
    if (what === "section") {
      if (section === "GENERAL") out.push(store);
      section = name.toUpperCase();
      if (section !== REMOVED_SECTION) out.push(["section", section]);
      if (section === "GENERAL") store = ["row", screen.find((t) => t[0] === "text" && t[1].startsWith("Store: "))[1], ""];
    } else if (!section || section === REMOVED_SECTION) continue;
    else if (what === "switch") {
      if (REMOVED.includes(name)) continue;
      // Only on the native screen: the old app took its colours from files and speaks English only.
      if (name === "Check for updates on launch") out.push(["row", "Theme", ""], ["text", "System", ""], ["row", "Language", ""], ["text", "System", ""]);
      out.push(["switch", RENAMED[name] ?? name, rest[0]]);
    } else if (what === "field") out.push(["field", name, rest[0]]);
    else if (what === "line") out.push(["row", name, ""], ["text", rest[0], ""]);
    else if (what === "button") {
      if (section === "BACKUP (GIT)" && out.at(-1)[0] !== "button") out.push(["row", "Repository", ""]);
      out.push(["button", name, rest[0], rest[1], rest[1] ? FORGETS[rest[2]] : ""]);
    } else if (switches.includes(name) || name in FIELDS || name.startsWith("Store: ") || /^\d\. /.test(name) || EXPLANATIONS.some((start) => name.startsWith(start))) continue;
    else if (ROWS.includes(name)) out.push(["row", name, ""]);
    else if (name in HEADINGS) out.push(["heading", HEADINGS[name]]);
    else if (name.startsWith("Last error: ")) out.push(["row", name, rest[0]]);
    else if (name.startsWith("✓ Imported ")) out.push(["text", name, ""]);
    else out.push(["text", worded(name), rest[0] === "badge-clipboard" ? "warning" : rest[0]]);
  }
  return out;
}

/** What the native screen showed, in the same form; one field alone while its page is open. */
export function shown(screen) {
  const out = [];
  let row = [];
  let last = [];
  const results = screen.filter((t) => t[0] === "footer").map((t) => t[1]);
  for (const t of [...screen, ["section"]]) {
    const [what, name, ...rest] = t;
    if (what === "text") {
      row.push(t);
      if (row.length === 2) assert.equal(name, last[1]);
      if (row.length === 2 && last[0] === "row") last[2] = rest[0];
      if (row.length <= 2 || name === "chevron.right") continue;
      if (Object.values(HEADINGS).includes(name)) out.push(["heading", name]);
      else if (last[0] === "field") last[2] = name;
      else out.push(t);
    } else if (what === "help") {
      const [, text, color] = rest[0];
      if (text.startsWith("⚠")) out.splice(out.findLastIndex((r) => r[1] === name) + 1, 0, ["text", text, color]);
      if (text.startsWith("Used most")) out.push(["text", text, color]);
    } else if (what === "section") {
      if (name) out.push(["section", SECTIONS[name]]);
    } else if (what === "footer") continue;
    else if (what === "row" || what === "switch") {
      row = [];
      last = what === "switch" ? t : name in FIELDS ? ["field", name, ""] : ["row", name, ""];
      out.push(last);
    } else out.push(what === "field" ? ["field", PLACEHOLDERS[name], ...rest] : t);
  }
  if (results.length) {
    assert.deepEqual(results, SECTIONS.map(() => results[0]));
    out.push(["text", results[0], ""]);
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
    this.seen.push({ calls: calls.slice(this.#reported).map((c) => [c.name, c.args]), screen: this.old.screen() && this.#expected(), typing: this.typing });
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
    const seen = calls.map((c) => [c.name, c.name === "confirm" ? worded(c.args) : c.args]);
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
