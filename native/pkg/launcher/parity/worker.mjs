import { Ours } from "./ours.mjs";
import { rows } from "./rows.mjs";
import { session } from "./session.mjs";
import { special } from "./special.mjs";

// Where the original waits for nobody, as after a refused refresh, the refusal ends up here.
process.on("unhandledRejection", () => {});

process.on("message", async ({ program, commands, work }) => {
  const ours = new Ours(program);
  const report = { sessions: 0, steps: 0, counts: {}, failures: [], rows: 0, special: 0 };
  for (const seed of work.sessions) {
    const { failure, steps, counts } = await session(seed, ours, commands);
    report.sessions++;
    report.steps += steps;
    for (const [k, n] of Object.entries(counts)) report.counts[k] = (report.counts[k] ?? 0) + n;
    if (failure) report.failures.push(failure);
  }
  ours.close();
  if (work.rows) {
    const drawn = await rows(program, work.rows);
    report.rows = drawn.count;
    report.failures.push(...drawn.failures);
  }
  if (work.special) {
    const again = new Ours(program);
    const { count, failures } = await special(again, commands);
    again.close();
    report.special = count;
    report.failures.push(...failures.map((f) => `special case ${f}`));
  }
  process.send(report, () => process.exit(0));
});
