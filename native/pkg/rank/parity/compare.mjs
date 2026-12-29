import { spawnSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";

const [jsc, port, rust] = process.argv.slice(2);
const TOLERANCE = 1e-9;

function run(command, args, input = "") {
  const { status, stdout, stderr } = spawnSync(command, args, { input, encoding: "utf8", maxBuffer: 1 << 30 });
  if (status !== 0) throw new Error(`${command} ${args} exited ${status}: ${stderr}`);
  return stdout.trimEnd().split("\n").map((line) => JSON.parse(line));
}
const answers = (command, args, cases) => run(command, args, cases.map((c) => JSON.stringify(c) + "\n").join(""));

function same(a, b) {
  if (typeof a === "number" && typeof b === "number") return a === b || Math.abs(a - b) <= TOLERANCE * Math.max(1, Math.abs(a));
  if (typeof a !== "object" || typeof b !== "object" || !a || !b) return a === b;
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length && keys.every((k) => k in b && same(a[k], b[k]));
}

// The two JSON writers print an f32 with different digits, so compare the f32 values.
const floats = ({ state, scores }) => ({
  state: { ...state, weights: state.weights.map(Math.fround) },
  scores: Object.fromEntries(Object.entries(scores).map(([key, score]) => [key, Math.fround(score)])),
});

const [reference] = run(jsc, ["-m", "reference.mjs"]);
const trained = answers(rust, [], reference.training);
const training = reference.training.map((input, i) => ({ input, want: floats(trained[i]) }));
const saved = training.map(({ input, want }, i) => ({ input: { saved: trained[i].saved, score_at_ms: input.score_at_ms }, want }));

// The old app adds these counts up in 32 bits, which wraps here; the true share of the morning gives a score of 0.8.
const most = 2 ** 32 - 1;
const item = { exec_count: most, last_used_ms: 1, tod_counts: [most, 1, 0, 0], dow_counts: [most, most], kind: "app" };
const full = { weights: [0, 0, 0, 1, 0, 0, 0], items: { "app:x": item }, kind_counts: { app: most }, train_examples: 1, last_event_ms: 1, trained_at_ms: 1 };
const counts = [{ input: { saved: JSON.stringify(full), score_at_ms: 8 * 3_600_000 }, want: floats({ state: full, scores: { "app:x": 0.8 } }) }];

const suites = [
  ["rank", "rank", reference.rank],
  ["long texts", "rank", reference.long],
  ["localeCompare", "rank", reference.collation],
  ["calc", "calc", reference.calc],
  ["file query", "files", reference.files],
  ["recents", "recents", reference.recents],
  ["recommender", "train", training],
  ["saved state", "load", saved],
  ["largest counts", "load", counts],
];

let failed = 0;
mkdirSync("out", { recursive: true });
for (const [name, mode, cases] of suites) {
  const got = answers(port, [mode], cases.map((c) => c.input)).map((answer) => (answer?.state ? floats(answer) : answer));
  if (got.length !== cases.length) throw new Error(`${name}: ${got.length} answers for ${cases.length} cases`);
  const wrong = cases.map((c, i) => ({ ...c, got: got[i] })).filter((c) => !same(c.want, c.got));
  console.log(`${name.padEnd(14)} ${String(cases.length).padStart(5)} cases  ${wrong.length} mismatches`);
  if (!wrong.length) continue;
  failed += wrong.length;
  writeFileSync(`out/${mode}-${name.replace(" ", "-")}.json`, JSON.stringify(wrong, null, 1));
  console.log(`  first: ${JSON.stringify(wrong[0].want).slice(0, 200)}\n    got: ${JSON.stringify(wrong[0].got).slice(0, 200)}`);
}
process.exit(failed ? 1 : 0);
