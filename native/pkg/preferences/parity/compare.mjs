import { execFile } from "node:child_process";
import { writeFileSync } from "node:fs";
import { availableParallelism } from "node:os";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { Worker } from "node:worker_threads";
import { models } from "./sessions.mjs";
import { cases, show } from "./special.mjs";

const SESSIONS = Number(process.argv[3] ?? 200);
const FIRST = Number(process.argv[4] ?? 1);
const LENGTH = 60;

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// Decided: the sentences of the new app are its own. A sentence of the old app may therefore read otherwise,
// but always the same way, and with the same numbers and items in the same order.
const isSentence = (text) => text.endsWith(".") || text.split(" ").length > 5;
const values = (text) => text.match(/\d+|\b(app|snippet|file|quicklink):\S+/g) ?? [];
const wording = new Map();
function agree(old, ours) {
  if (Array.isArray(old)) return Array.isArray(ours) && old.length === ours.length && old.every((x, i) => agree(x, ours[i]));
  if (typeof old !== "string" || typeof ours !== "string" || !isSentence(old)) return same(old, ours);
  const left = values(ours);
  if (!values(old).every((v) => left.splice(0, left.indexOf(v) + 1 || left.length + 1).length)) return false;
  const [a, b] = [old, ours].map((text) => text.replace(/\d+/g, "#"));
  if (!wording.has(a)) wording.set(a, b);
  return ours !== "" && wording.get(a) === b;
}

async function native(mode, all, part = 0) {
  const path = fileURLToPath(new URL(`.build/${mode}-${part}.json`, import.meta.url));
  writeFileSync(path, JSON.stringify(all));
  const { stdout } = await promisify(execFile)(process.argv[2], [mode, path], { maxBuffer: 1 << 30 });
  return stdout.trimEnd().split("\n").map((line) => JSON.parse(line));
}

const inWorker = (seeds) =>
  new Promise((resolve, reject) => {
    const done = [];
    const worker = new Worker(new URL("./worker.mjs", import.meta.url), { workerData: { seeds, pool, length: LENGTH } });
    // React leaves a message channel open, so a worker never ends by itself.
    worker.on("error", reject).on("message", (s) => {
      if (done.push(s) === seeds.length) worker.terminate().then(() => resolve(done));
    });
  });

function difference({ steps, seen }, got) {
  let want = [];
  let calls = [];
  for (const [i, step] of steps.entries()) {
    want.push(...seen[i].calls);
    calls.push(...got[i].calls);
    const at = `step ${i} ${JSON.stringify(step).slice(0, 300)}`;
    if (!got[i].screen) return { at, old: want, native: calls };
    const { screen } = seen[i];
    // Some steps are one for the old screen and two for the native one: compare after the second.
    if (!screen && steps[i + 1]?.do === "answer" && ["open", "press"].includes(step.do)) continue;
    if (!agree(want, calls)) return { at, old: want, native: calls };
    want = [];
    calls = [];
    if (!screen) continue;
    // Fixed: the settings are there while git is still being asked for the status.
    const hidden = screen.findIndex((t) => t[1] === "BACKUP (GIT)") + 1;
    let ours = got[i].screen;
    if (screen[hidden][1] === "IMPORT") ours = ours.toSpliced(hidden, ours.findIndex((t) => t[1] === "IMPORT") - hidden);
    const k = Array.from({ length: Math.max(screen.length, ours.length) }, (_, n) => n).find((n) => !agree(screen[n], ours[n]));
    if (k !== undefined) return { at, old: screen[k], native: ours[k] };
  }
}

let failed = 0;
const pool = models();
(await native("scores", pool)).forEach((scores, i) => (pool[i].scores = scores));

const special = cases(pool);
const shown = [];
for (const c of special) shown.push(await show(c));
(await native("replay", shown.map((s) => s.steps))).forEach((got, i) => {
  const c = special[i];
  const ours = c.look({ calls: got.flatMap((g) => g.calls), screen: got.at(-1).screen ?? [] });
  const ok = same(shown[i].old, c.old) && same(ours, c.native);
  if (!ok) failed += 1;
  console.log(`${ok ? "ok  " : "FAIL"}  ${c.name}\n        old ${JSON.stringify(shown[i].old)}  native ${JSON.stringify(ours)}`);
});

const seeds = Array.from({ length: SESSIONS }, (_, i) => FIRST + i);
const hands = Math.min(availableParallelism(), 8);
const share = async (part) => {
  const played = await inWorker(seeds.filter((s) => s % hands === part));
  const got = await native("replay", played.map((s) => s.steps), part);
  return played.map((s, i) => ({ ...s, wrong: difference(s, got[i]) }));
};
const sessions = (await Promise.all(Array.from({ length: hands }, (_, part) => share(part)))).flat();
let wrong = 0;
sessions.forEach((s) => {
  const d = s.wrong;
  if (d && ++wrong <= 5) console.log(`FAIL  session ${s.seed}, ${d.at}\n        old ${JSON.stringify(d.old)}\n        native ${JSON.stringify(d.native)}`);
});
const rewritten = [...wording].filter(([old, ours]) => old !== ours).length;
const steps = sessions.reduce((n, s) => n + s.steps.length, 0);
console.log(`${special.length - failed} of ${special.length} special cases, ${SESSIONS - wrong} of ${SESSIONS} sessions (${steps} steps) agree; ${rewritten} sentences in other words`);
process.exit(failed + wrong ? 1 : 0);
