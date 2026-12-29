import { fork } from "node:child_process";
import { availableParallelism } from "node:os";
import { lists } from "./rows.mjs";

const [program, reference, count = "400"] = process.argv.slice(2);
const seeds = (n, from = 0, by = 1) => Array.from({ length: Math.ceil((n - from) / by) }, (_, i) => from + i * by);
const KINDS = ["cmd", "app", "snippet", "quicklink", "file", "clip", "skill", "calc"].map((k) => `ran ${k}`);
const MODES = ["All", "Snippets", "Quicklinks", "Clipboard", "Files", "Screenshots", "Skills"].map((m) => `Mode.${m}`);

const assembled = await lists(program, reference, seeds(300));
const workers = availableParallelism();
const reports = await Promise.all(
  seeds(workers).map(
    (w) =>
      new Promise((resolve, reject) => {
        const worker = fork(new URL("worker.mjs", import.meta.url));
        worker.once("message", resolve);
        worker.once("exit", (code) => reject(new Error(`a worker ended with ${code}`)));
        worker.send({ program, commands: assembled.commands, work: { sessions: seeds(Number(count), w, workers), rows: seeds(400, w, workers), special: w === 0 } });
      }),
  ),
);

const sum = (key) => reports.reduce((n, r) => n + r[key], 0);
const counts = {};
for (const r of reports) for (const [k, n] of Object.entries(r.counts)) counts[k] = (counts[k] ?? 0) + n;
const failures = [...assembled.failures, ...reports.flatMap((r) => r.failures)];

for (const k of [...KINDS, ...MODES]) if (!counts[k]) failures.push(`no session has “${k}”`);

const list = (keys) => keys.map((k) => `${k.replace(/^ran |^Mode\./, "")} ${counts[k] ?? 0}`).join(", ");
console.log(`list assembly: ${assembled.commands.length} commands and settings panes and ${assembled.count} lists, against the Rust functions`);
console.log(`row text: ${sum("rows")} rows, against the original component`);
console.log(`sessions: ${sum("sessions")}, ${sum("steps")} steps: calls and events compared after every one, the open list ${counts["lists compared"]} times; ${counts["OpenQuicklink"]} quicklinks with their answers`);
console.log(`  answers: ${counts["answers in order"]} in order, ${counts["answers out of order"]} out of order, ${counts["late answer ours must ignore"]} given to ours only, as they came too late`);
console.log(`  the chosen row moved with the list: ${counts["selection followed its row"]}; typed again because sorting depends on the engine: ${counts["order left to the engine"]}`);
console.log(`  rows run: ${list(KINDS)}`);
console.log(`  lists entered: ${list(MODES)}`);
console.log(`special cases: ${sum("special")}, both behaviours checked`);
console.log(`mismatches: ${failures.length}`);
for (const f of failures.slice(0, 10)) console.log(f.slice(0, 3000));
process.exit(failures.length ? 1 : 0);
