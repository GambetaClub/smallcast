import { parentPort, workerData } from "node:worker_threads";
import { play } from "./sessions.mjs";

const { seeds, pool, length } = workerData;
for (const seed of seeds) {
  const { steps, seen } = await play(seed, pool, length);
  parentPort.postMessage({ seed, steps, seen });
}
