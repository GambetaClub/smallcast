import { Difference } from "./compare.mjs";
import { Pair } from "./pair.mjs";
import { REMOVED } from "./rows.mjs";
import { Random, World } from "./world.mjs";

const STEPS = 40;
const MODES = ["search.snippets", "search.quicklinks", "show.clipboard", "files.find", "files.screenshots", "skills.search"];
const SEPARATE = /^(clip|snippet|quicklink|cmd|app|file|skill|calc):/;

const fails = (r, n) => (r.chance(0.12) ? `failure ${n}` : "");
const flip = (text) => (text === text.toUpperCase() ? text.toLowerCase() : text.toUpperCase());

function query(r, world, state) {
  const names = [...state.rows.map((row) => row[0]), ...world.apps.map((a) => a.name), ...world.snippets.map((s) => s.name)];
  const name = r.pick(names) ?? "terminal";
  const words = name.split(" ");
  const letters = [...name];
  const cut = (from, to) => letters.slice(from, to).join("");
  const kinds = {
    more: () => state.query + r.pick([..."aeiorst 1"]),
    less: () => [...state.query].slice(0, -1).join(""),
    one: () => [...r.pick(words)][0],
    two: () => cut(0, 2),
    start: () => cut(0, 3 + r.int(5)),
    word: () => r.pick(words),
    typo: () => cut(0, 2) + cut(3, 3 + r.int(6)),
    keyword: () => r.pick([...world.snippets, ...world.quicklinks])?.keyword ?? "re",
    capitals: () => flip(cut(0, 5)),
    folder: () => r.pick(["/", " /", "/doc", "/ a b"]),
    files: () => r.pick([":png ", ":newest", ":img :pdf report", "a :x-y b", ":PNG", "report  q3 "]),
    sum: () => r.pick(["1+1", "12*(3+4)", "10% of 250", "2^10", "1234567*8", "sqrt(16) =", "7-"]),
    nothing: () => r.pick(["zzqx", "zzqx ", "  zzqxy", "ю жъ"]),
    blank: () => r.pick(["", " ", "  "]),
  };
  return kinds[r.weighted({ more: 4, less: 3, one: 2, two: 2, start: 4, word: 3, typo: 2, keyword: 2, capitals: 1, folder: 2, files: 2, sum: 2, nothing: 2, blank: 2 })]();
}

class Player {
  constructor(pair, r) {
    this.pair = pair;
    this.r = r;
    this.failures = 0;
  }

  get rows() { return this.pair.seen?.keys ?? []; }

  // Keys do nothing on files from an earlier search, which the original would open.
  get stale() {
    const { state, filesFit } = this.pair;
    return (state.mode === "Mode.Files" && filesFit !== state.query) || (state.mode === "Mode.Screenshots" && filesFit !== "screenshots");
  }

  async deliver() {
    const { pair, r } = this;
    const wanted = pair.pending.filter((q) => q.live);
    const p = r.pick(wanted.length && r.chance(0.7) ? wanted : pair.pending);
    if (!p) return;
    pair.count(pair.pending.indexOf(p) > 0 ? "answers out of order" : "answers in order");
    const why = p.back || (p.is === "CopyText" && p.call.command === "write_text") ? "" : fails(r, ++this.failures);
    if (p.is === "LoadLists" && !why) pair.world.change();
    if (p.is === "LoadClipboard" && r.chance(0.3)) pair.world.copy();
    await pair.deliver(p, !why, why && (r.chance(0.3) ? `${why} ünï` : why));
  }

  async run(row, how) {
    const { pair, r } = this;
    const key = this.rows[row];
    if (key === undefined) return;
    if (key.startsWith("snippet:") && (pair.pasting > pair.now || pair.pending.some((p) => p.call?.command === "execute_snippet"))) return;
    pair.count(`ran ${SEPARATE.exec(key)[1]}`);
    if (key.startsWith("quicklink:")) {
      const link = pair.world.quicklinks.find((q) => `quicklink:${q.id}` === key);
      if (!link) return;
      if (/\{[^}]+\}/.test(link.url)) return pair.runQuicklink(row, r.times(4, () => (r.chance(0.15) ? null : r.pick(["", "two words", "ünï&=", "{a}"]))));
    }
    if (key.startsWith("snippet:") && !pair.world.snippets.some((s) => `snippet:${s.id}` === key)) return;
    if (key.startsWith("clip:") && !pair.world.clipboard.some((c) => `clip:${c.id}` === key)) return;
    await (how === "click" ? pair.click(row) : pair.key("Enter"));
  }

  async command(id) {
    const { pair } = this;
    if (pair.state.label) await pair.closeChip();
    const name = pair.world.commands.find((c) => c.id === id).name;
    await pair.type(name);
    const row = this.rows.indexOf(`cmd:${id}`);
    if (row >= 0) await this.run(row, "click");
  }

  async remove() {
    const { pair, r } = this;
    const key = this.rows[pair.state.selected];
    const known = [...pair.world.snippets, ...pair.world.quicklinks, ...pair.world.clipboard].some((x) => key?.endsWith(`:${x.id}`));
    if (!known) return;
    const press = () => pair.key(pair.state.query || r.chance(0.5) ? "Delete" : "Backspace", { meta: true });
    await press();
    if (key.startsWith("clip:")) {
      await pair.deliver(pair.pending.at(-1), !r.chance(0.1), `failure ${++this.failures}`);
      await pair.deliver(pair.pending.at(-1), true);
    } else if (r.chance(0.7)) await press();
  }

  async save() {
    const { pair, r } = this;
    const { old, world } = pair;
    const [view, kind] = pair.state.view;
    const snippet = view === "create" ? kind === "snippet" : !!document.querySelector("#form-text");
    const name = world.name();
    await old.type(name, document.querySelector("#form-name"));
    const field = document.querySelector("#form-text, #form-url");
    const value = snippet ? "new text" : "https://new.example.com/{x}";
    await old.type(value, field);
    const item = { ...(snippet ? world.snippet() : world.quicklink()), name, ...(snippet ? { text: value, sensitive: false } : { url: value, open_in: "default_browser" }) };
    const list = snippet ? "snippets" : "quicklinks";
    delete item.keyword;
    if (view === "edit") {
      item.id = kind;
      world[list] = world[list].map((x) => (x.id === kind ? item : x));
    } else world[list] = [...world[list], item];
    const record = old.record;
    old.record = (call) => (/^(create|update)_/.test(call.command) ? call.resolve(item) : record(call));
    await pair.step("form", () => old.key("Enter", { meta: true }, field), { is: "Saved" });
    old.record = record;
    const back = pair.pending.at(-1);
    back.back = true;
    this.pair.count("saved a form");
    if (r.chance(0.7)) await pair.deliver(back, true);
  }

  async visible() {
    const { pair, r } = this;
    const { state } = pair;
    const some = this.rows.length > 0;
    const selected = this.rows[state.selected] ?? "";
    const actions = {
      type: () => pair.type(query(r, pair.world, state)),
      arrow: () => some && pair.key(...r.pick([["ArrowDown"], ["ArrowDown"], ["ArrowUp"], ["ArrowDown", { shift: true }], ["n", { ctrl: true }], ["j", { ctrl: true }], ["p", { ctrl: true }], ["k", { ctrl: true }]])),
      enter: () => (some ? !this.stale && this.run(state.selected, "enter") : pair.key("Enter")),
      open: () => !this.stale && /^(file|skill):/.test(selected) && pair.key("Enter", { meta: true }),
      click: () => some && this.run(r.int(this.rows.length), "click"),
      point: () => some && pair.point(r.int(this.rows.length)),
      menu: async () => {
        if (!some) return;
        await pair.rightClick(r.int(this.rows.length));
        if (pair.state.menu) await (r.chance(0.6) ? pair.copyPath() : r.chance(0.5) ? pair.closeMenu() : pair.type(`${state.query}a`));
      },
      chip: () => state.label && pair.closeChip(),
      mode: () => this.command(r.pick(MODES)),
      command: () => this.command(r.pick(pair.world.commands).id),
      copy: () => !this.stale && pair.key(...r.pick([["c", { meta: true }], ["C", { meta: true, shift: true }], ["c", { meta: true, shift: true }], ["r", { meta: true }], ["R", { meta: true }]])),
      remove: () => !this.stale && this.remove(),
      edit: () => pair.key(r.pick(["e", "E"]), { meta: true }),
      view: () => pair.key(...r.pick([["n", { meta: true }], ["N", { meta: true }], [",", { meta: true }]])),
      clear: () => state.selected === 0 && pair.key("u", { ctrl: true }),
      other: () => pair.key(...r.pick([["N", { ctrl: true, shift: true }], ["x", { ctrl: true }], ["n", { ctrl: true, alt: true }], ["x", { meta: true }], ["Backspace", {}], ["Tab", {}]])),
      escape: () => pair.key("Escape"),
      blur: () => pair.hidden(),
      error: () => state.error && pair.closeError(),
      deliver: () => this.deliver(),
      wait: () => pair.wait(r.pick([16, 60, 349, 350, 600, 700, 1100, 4000, 6000])),
      reopen: () => pair.openPreferences(),
    };
    const special = /^(file|skill):/.test(selected) ? 8 : 0;
    const weights = { type: 18, arrow: 14, enter: 13, open: special / 4, click: state.label ? 14 : 8, point: 5, menu: special, chip: 3, mode: 9, command: 3, copy: 1 + special, remove: 3, edit: 1, view: 0.7, clear: 1, other: 1.5, escape: 1.5, blur: 0.7, error: 3, deliver: pair.moved ? 45 : 26, wait: 8, reopen: 0.3 };
    const name = r.weighted(weights);
    this.last = name;
    pair.count(`step ${name}`);
    await actions[name]();
  }

  async elsewhere() {
    const { pair, r } = this;
    const form = ["create", "edit"].includes(pair.state.view[0]);
    const name = r.weighted({ back: 5, save: form ? 6 : 0, deliver: 3, wait: 1, blur: 1 });
    this.last = `elsewhere ${name}`;
    pair.count(`step ${this.last}`);
    if (name === "back") {
      const back = pair.pending.find((p) => p.back);
      return back ? pair.deliver(back, true) : pair.back();
    }
    if (name === "save") return pair.pending.some((p) => p.back) ? undefined : this.save();
    if (name === "deliver") return this.deliver();
    if (name === "wait") return pair.wait(r.pick([16, 700, 6000]));
    return pair.hidden();
  }

  async away() {
    const { pair, r } = this;
    const name = r.weighted({ open: 6, clipboard: 3, preferences: 0.3, deliver: 5, wait: 2 });
    this.last = `away ${name}`;
    pair.count(`step ${this.last}`);
    if (name === "open") return pair.open(false);
    if (name === "clipboard") return pair.open(true);
    if (name === "preferences") return pair.openPreferences();
    if (name === "deliver") return this.deliver();
    return pair.wait(r.pick([16, 500, 1100, 5000]));
  }

  async play() {
    const { pair } = this;
    await pair.open(false);
    for (let i = 0; i < STEPS; i++) {
      this.at = i;
      if (!pair.visible) await this.away();
      else if (pair.state.view[0] !== "palette") await this.elsewhere();
      else await this.visible();
    }
  }
}

export async function session(seed, ours, commands) {
  const r = new Random(seed);
  const now = 1_798_500_000_000 + r.int(1e9);
  const world = new World(r, now);
  world.commands = commands;
  const known = [...world.snippets.map((s) => `snippet:${s.id}`), ...world.apps.map((a) => `app:${a.path}`), ...[...MODES, ...REMOVED].map((id) => `cmd:${id}`)];
  const recents = r.times(r.int(8), (i) => ({ key: r.pick(known), at_ms: now - 1000 * (i + 1) })).filter((x, i, all) => all.findIndex((y) => y.key === x.key) === i);
  const pair = new Pair(ours, world, now);
  const player = new Player(pair, r);
  let failure = null;
  try {
    await pair.start(recents);
    await player.play();
  } catch (e) {
    failure = `session ${seed}, step ${player.at} (${player.last}), ${pair.state?.mode} “${pair.state?.query}”: ${e instanceof Difference ? e.message : e.stack}`;
  }
  try {
    await pair.stop();
  } catch (e) {
    failure ??= `session ${seed}: ${e.stack}`;
  }
  return { failure, steps: player.at + 1, counts: pair.counts };
}
