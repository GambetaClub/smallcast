import { ADDED, Difference, same, sameRow } from "./compare.mjs";
import { Old } from "./old.mjs";
import { Ours } from "./ours.mjs";
import { rust } from "./rust.mjs";
import { Random, World } from "./world.mjs";

const NOW = 1_798_500_000_000;
const MAKERS = {
  snippets: ["snippet", "snippet"], quicklinks: ["quicklink", "quicklink"], apps: ["app", "app"],
  clipboard: ["clip", "clipboard"], files: ["file", "file"], skills: ["skill", "skill"],
};
// Decided in docs/adr/0003: the new app leaves these out, so the old one is compared without them.
export const REMOVED = ["show.agents", "show.vite", "show.docker", "show.stats", "github.prs", "github.issues", "github.assigned"];
const byText = (a, b) => (a.key < b.key ? -1 : 1);

async function rowsCase(seed, ours) {
  const world = new World(new Random(seed), NOW);
  const lists = Object.fromEntries(Object.entries(MAKERS).map(([list, [make]]) => [list, world.r.times(world.r.int(3), () => world[make]())]));
  const entries = Object.entries(MAKERS).flatMap(([list, [, kind]]) =>
    lists[list].map((x) => ({ kind, ...x })),
  );
  const old = new Old({ now: NOW, recents: {}, record: ({ command, resolve }) => {
    if (command === "list_palette") resolve(entries);
    if (command === "get_settings") resolve({ show_snippets_inline: true, show_quicklinks_inline: true });
  } });
  await old.mount();
  const seen = old.see().rows.map((row) => ({ key: `${row.title.toWellFormed().replace("\ufffd…", "…")} ${row.badge} ${row.subtitle}`, row })).sort(byText);
  await old.unmount();
  const got = (await ours.ask({ op: "rows", lists, now: NOW })).map((row) => ({ key: `${row[0]} ${row[2]} ${row[1]}`, row })).sort(byText);
  same("number of rows", seen.length, got.length);
  seen.forEach(({ row }, i) => sameRow(row, got[i].row));
  return seen.length;
}

export async function rows(program, seeds) {
  const ours = new Ours(program);
  let count = 0;
  const failures = [];
  for (const seed of seeds) {
    try {
      count += await rowsCase(seed, ours);
    } catch (e) {
      if (!(e instanceof Difference)) throw e;
      failures.push(`rows ${seed}: ${e.message}`);
    }
  }
  ours.close();
  return { count, failures };
}

const KEYS = { command: "cmd:id", snippet: "snippet:id", quicklink: "quicklink:id", app: "app:path" };

export async function lists(program, reference, seeds) {
  const ours = new Ours(program);
  const worlds = seeds.map((seed) => {
    const world = new World(new Random(seed), NOW);
    const some = (list) => list.map((x) => ({ ...x, deleted: world.r.chance(0.2) }));
    return { snippets: some(world.snippets), quicklinks: some(world.quicklinks), apps: world.apps };
  });
  const isKept = (x) => !REMOVED.includes(x.id);
  const original = rust(reference, worlds);
  const theirs = original.map((list) => list.filter(isKept));
  const commands = theirs[0].filter((x) => x.kind === "command").map(({ kind, ...command }) => command);
  const failures = [];
  const compare = (what, want, got) => {
    try {
      same(what, want, got);
    } catch (e) {
      failures.push(e.message);
    }
  };
  compare("commands that only the old app has", [...REMOVED].sort(), original[0].filter((x) => !isKept(x)).map((x) => x.id).sort());
  const own = await ours.ask({ op: "commands" });
  compare("commands that only the new app has", ADDED, own.filter((x) => ADDED.includes(x.id)).map((x) => x.id));
  compare("commands and settings panes", commands.map(({ id, name, subtitle, keyword = "" }) => ({ id, name, subtitle, keyword })), own.filter((x) => !ADDED.includes(x.id)));
  for (const [i, { snippets, quicklinks, apps }] of worlds.entries()) {
    const keys = theirs[i].map((x) => KEYS[x.kind].replace(/:(\w+)/, (_, field) => `:${x[field]}`));
    const kept = (list) => list.filter((x) => !x.deleted);
    const listed = await ours.ask({ op: "unfiltered", lists: { snippets: kept(snippets), quicklinks: kept(quicklinks), apps } });
    compare(`list ${i}`, keys, listed.filter((key) => !ADDED.some((id) => key === `cmd:${id}`)));
  }
  ours.close();
  return { commands, count: worlds.length, failures };
}
