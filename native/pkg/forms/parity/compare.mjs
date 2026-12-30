import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { play } from "./original.mjs";
import { session } from "./sessions.mjs";

const COUNT = Number(process.argv[2] ?? 500);

// x, width and height that Switchblade gives them: its view_snippet_editor.blood and view_quicklinks.blood.
const FOOTER = [1, 748, 35];
const SNIPPET = { name: [131, 552, 30], keyword: [131, 552, 30], text: [131, 552, 162], footer: FOOTER };
const QUICKLINK = { keyword: [163, 190, 30], name: [163, 460, 30], url: [163, 460, 30], footer: FOOTER };

// The fields stand in the order of Switchblade, and Tab follows it.
const ORDER = { snippet: ["name", "keyword", "text", "sensitive"], quicklink: ["keyword", "name", "url", "open_in"] };
const MISSING = { "Name is required": "name", "Text is required for snippets": "text", "URL is required for quicklinks": "url" };
function after(kind, stop, back) {
  if (stop === "peek") return back ? "keyword" : "text";
  const order = ORDER[kind];
  const at = order.indexOf(stop);
  return order[(at < 0 ? (back ? 3 : 0) : at + (back ? 3 : 1)) % 4];
}

function focused(old, one, op, stop) {
  if (!op) return old.kind === "snippet" ? "name" : one.item ? "url" : "keyword";
  if (op.op === "tab") return after(old.kind, stop, op.back);
  return MISSING[old.raised] ?? old.focus;
}

/// What the old form says, in the words and the places of the new one.
function rewritten({ kind, name, keyword, url, sensitive, seen }, { item }, { stop, error }) {
  const banner = seen.indexOf("? Press");
  const form = banner < 0 ? seen : seen.slice(0, seen.lastIndexOf("Delete", banner));
  const word = ["Keyword", keyword || "Optional, e.g. sig"];
  const choosing = stop === "open_in";
  return [
    "chevron.left", item ? "Edit item" : "New itemSnippetQuicklink",
    ...(kind === "snippet"
      ? ["Name", name || "e.g. Email signature", ...word, "Text", ...(sensitive ? [form.includes("TextHide") ? "Hide" : "Peek"] : []),
         "Treat as sensitive", "Hides the value in the palette list and masks it here. Run / paste still works as normal.", "text.quote"]
      : [...word, "Name", name || "e.g. GitHub search", "URL", url || "https://github.com/search?q={query}", "Open in", "Default browserGoogle ChromeSafari",
         ...(error ? [] : ["Use {placeholder} in the URL for arguments."]), "link"]),
    form.endsWith("Saving…") ? "Saving…" : kind === "snippet" ? "Snippets" : "Quicklinks",
    choosing ? "Next browser↵" : "Next Field⇥", item ? "Delete⌘⌫" : "", "Cancel⎋", choosing ? "Save⌘↵" : "Save↵",
    banner < 0 ? "" : `Delete${item.name}? Press⌘⌫again to confirm,Escto cancel.`,
  ].join("");
}

const snippet = { id: "id-1", kind: "snippet", name: "Mail", keyword: "sig", text: "hello", created_at: "", updated_at: "" };
const save = { op: "save", mod: "Meta" };
const saved = (field) => (steps) => steps.at(-1).calls[0][1].input[field];
const closed = (steps) => steps.at(-1).closed;
const FIXED = [
  { what: "a cleared keyword is removed", item: snippet, clipboard: "", ops: [{ op: "click", on: "keyword" }, { op: "erase", from: 0, to: 9, key: "Backspace" }, save], read: saved("keyword"), old: null, now: "" },
  { what: "a copied link loses its line break", create: "quicklink", clipboard: "https://example.com\n", ops: [{ op: "click", on: "name" }, { op: "type", from: 0, to: 0, text: "Site" }, save], read: saved("url"), old: "https://example.com\n", now: "https://example.com" },
  { what: "Escape works after a click beside the fields", create: "snippet", clipboard: "", ops: [{ op: "click", on: "title" }, { op: "escape" }], read: closed, old: "", now: "cancel" },
  { what: "Command+Return works after a click beside the fields", item: snippet, clipboard: "", ops: [{ op: "click", on: "title" }, save], read: (steps) => steps.at(-1).calls.length, old: 0, now: 1 },
];

const squeeze = (s) => s.replace(/\s+/g, "").toUpperCase();
// The old backend ignores the null that a cleared keyword sends; the new store removes on "".
const cleared = ([command, args]) => [command, args.input?.keyword === null ? { input: { ...args.input, keyword: "" } } : args];
const sorted = (v) => (v && typeof v === "object" && !Array.isArray(v) ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sorted(v[k])])) : v);
const calls = (step) => step.calls.map(cleared).map(([command, args]) => [command, sorted(args)]);

const VALUES = ["name", "keyword", "text", "url"];

/// `before` holds the two steps before this one, and the last error.
function difference(old, now, one, op, before) {
  const wrong = [];
  const check = (what, a, b) => JSON.stringify(a) !== JSON.stringify(b) && wrong.push(`${what}: old ${JSON.stringify(a)}, new ${JSON.stringify(b)}`);
  check("closed", old.closed, now.closed);
  check("calls", calls(old), calls(now));
  if (!old.closed) {
    check("focus", focused(old, one, op, before.stop), now.focus);
    // An error stays until something is typed or another field is chosen, not for six seconds.
    if (old.raised) check("error", old.raised, now.error);
    else if (now.error && (now.error !== before.said || (old.kind === before.old.kind && VALUES.some((what) => old[what] !== before.old[what])))) check("error", "", now.error);
    for (const what of ["kind", "name", "keyword", "text", "url", "open_in", "sensitive"]) check(what, old[what] ?? null, now[what] ?? null);
    check("visible text", squeeze(rewritten(old, one, now)), squeeze(now.seen));
    const [whole, drawn] = [squeeze(old.area ?? ""), squeeze(now.area ?? "")];
    if (!whole.includes(drawn) || (whole && !drawn)) check("text area", whole, drawn);
    check("secret readable", false, now.leaked);
    check("own focus record wrong", false, now.drifted);
    check("boxes outside the window", 0, now.outside);
    check("box sizes", sorted(now.kind === "snippet" ? SNIPPET : QUICKLINK), sorted(now.boxes));
  }
  return wrong;
}

function native(sessions) {
  writeFileSync(".build/sessions.json", JSON.stringify(sessions));
  const out = execFileSync(".build/forms", [".build/sessions.json"], { encoding: "utf8", maxBuffer: 2 ** 30 });
  return out.trim().split("\n").map((line) => JSON.parse(line));
}

const sessions = Array.from({ length: COUNT }, (_, seed) => session(seed));
const theirs = [];
for (const one of [...sessions, ...FIXED]) theirs.push(await play(one));
const following = (one, i) => ({ ...one, focus: theirs[i][0].focus, ops: one.ops.map((op, at) => ({ ...op, focus: theirs[i][at + 1]?.focus })) });
const ours = native([...sessions, ...FIXED].map(following));
let steps = 0;
const failures = [];
for (const [seed, one] of sessions.entries()) {
  const [old, now] = [theirs[seed], ours[seed]];
  const before = {};
  for (let i = 0; i < Math.max(old.length, now.length); i++) {
    steps++;
    const wrong = old[i] && now[i] ? difference(old[i], now[i], one, one.ops[i - 1], before) : [`one side ended after ${i} steps`];
    if (!wrong.length) {
      Object.assign(before, { old: old[i], said: old[i].raised || now[i].error, stop: old[i].focus === "none" ? now[i].stop : old[i].focus });
      continue;
    }
    failures.push(`session ${seed}, step ${i} ${JSON.stringify(one.ops[i - 1] ?? "open")}\n  ${wrong.join("\n  ")}`);
    break;
  }
}
for (const [i, one] of FIXED.entries()) {
  const [old, now] = [theirs[COUNT + i], ours[COUNT + i]].map(one.read);
  const right = old === one.old && now === one.now;
  console.log(`${right ? "fixed" : "WRONG"}: ${one.what}: old ${JSON.stringify(old)}, new ${JSON.stringify(now)}`);
  if (!right) failures.push(`${one.what}: expected old ${JSON.stringify(one.old)}, new ${JSON.stringify(one.now)}`);
}
console.log(`sessions: ${COUNT}, steps: ${steps}, failures: ${failures.length}`);
failures.slice(0, 8).forEach((f) => console.log(f));
process.exit(failures.length ? 1 : 0);
