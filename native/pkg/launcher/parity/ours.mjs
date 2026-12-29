import { spawn } from "node:child_process";
import { createInterface } from "node:readline";

export class Ours {
  constructor(program) {
    this.child = spawn(program, { stdio: ["pipe", "pipe", "inherit"] });
    this.lines = createInterface({ input: this.child.stdout })[Symbol.asyncIterator]();
  }

  async ask(op) {
    this.child.stdin.write(JSON.stringify(op) + "\n");
    const { value, done } = await this.lines.next();
    if (done) throw new Error(`the Blood program ended at ${JSON.stringify(op).slice(0, 400)}`);
    return JSON.parse(value);
  }

  close() {
    this.child.stdin.end();
  }
}
