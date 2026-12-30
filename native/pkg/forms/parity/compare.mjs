import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { play } from "./original.mjs";
import { session } from "./sessions.mjs";

const COUNT = Number(process.argv[2] ?? 500);

// x, width and height that palette.css gives a 760 x 500 panel; the footer's border line is a box of its own.
const FIELD = [15, 730, 34];
const boxes = (snippet) => ({ name: FIELD, ...(snippet ? { text: [15, 730, 120] } : { url: FIELD }), keyword: FIELD, footer: [1, 758, 31] });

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

function difference(old, now) {
  const wrong = [];
  const check = (what, a, b) => JSON.stringify(a) !== JSON.stringify(b) && wrong.push(`${what}: old ${JSON.stringify(a)}, new ${JSON.stringify(b)}`);
  check("closed", old.closed, now.closed);
  check("calls", calls(old), calls(now));
  if (!old.closed) {
    for (const what of ["focus", "error", "kind", "name", "keyword", "text", "url", "open_in", "sensitive"]) check(what, old[what] ?? null, now[what] ?? null);
    check("visible text", squeeze(old.seen), squeeze(now.seen));
    const [whole, drawn] = [squeeze(old.area ?? ""), squeeze(now.area ?? "")];
    if (!whole.includes(drawn) || (whole && !drawn)) check("text area", whole, drawn);
    check("secret readable", false, now.leaked);
    check("own focus record wrong", false, now.drifted);
    check("boxes outside the window", 0, now.outside);
    check("box sizes", sorted(boxes(now.kind === "snippet")), sorted(now.boxes));
  }
  return wrong;
}

function native(sessions) {
  writeFileSync(".build/sessions.json", JSON.stringify(sessions));
  const out = execFileSync(".build/forms", [".build/sessions.json"], { encoding: "utf8", maxBuffer: 2 ** 30 });
  return out.trim().split("\n").map((line) => JSON.parse(line));
}

const sessions = Array.from({ length: COUNT }, (_, seed) => session(seed));
const ours = native([...sessions, ...FIXED]);
let steps = 0;
const failures = [];
for (const [seed, one] of sessions.entries()) {
  const theirs = await play(one);
  for (let i = 0; i < Math.max(theirs.length, ours[seed].length); i++) {
    steps++;
    const wrong = theirs[i] && ours[seed][i] ? difference(theirs[i], ours[seed][i]) : [`one side ended after ${i} steps`];
    if (!wrong.length) continue;
    failures.push(`session ${seed}, step ${i} ${JSON.stringify(one.ops[i - 1] ?? "open")}\n  ${wrong.join("\n  ")}`);
    break;
  }
}
for (const [i, one] of FIXED.entries()) {
  const [old, now] = [await play(one), ours[COUNT + i]].map(one.read);
  const right = old === one.old && now === one.now;
  console.log(`${right ? "fixed" : "WRONG"}: ${one.what}: old ${JSON.stringify(old)}, new ${JSON.stringify(now)}`);
  if (!right) failures.push(`${one.what}: expected old ${JSON.stringify(one.old)}, new ${JSON.stringify(one.now)}`);
}
console.log(`sessions: ${COUNT}, steps: ${steps}, failures: ${failures.length}`);
failures.slice(0, 8).forEach((f) => console.log(f));
process.exit(failures.length ? 1 : 0);
