import { spawnSync } from "node:child_process";

export function rust(program, cases) {
  const { status, stdout, stderr } = spawnSync(program, { input: cases.map((c) => JSON.stringify(c) + "\n").join(""), encoding: "utf8", maxBuffer: 1 << 30 });
  if (status !== 0) throw new Error(`${program} exited ${status}: ${stderr}`);
  return stdout.trimEnd().split("\n").map((line) => JSON.parse(line));
}
