import { FIELDS, START, Session, groupOf } from "./session.mjs";

const MODEL = ["recommend_status", "recommend_train", "recommend_clear"];
const ACTIONS = ["backup_init", "backup_sync", "backup_pull", "backup_force_push"];
const FEATURES = ["bias", "frequency", "recency", "time_of_day", "day_of_week", "same_session", "kind_prior"];
const SWITCHES = [
  "Launch at login", "Include snippets in search", "Include quicklinks in search", "Smart palette ranking", "Enable git backup", "Include analytics.jsonl",
  "Check for updates on launch",
];
const DAY = 86_400_000;

export function dice(seed) {
  let a = seed * 0x9e3779b1;
  const next = () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const upTo = (n) => Math.floor(next() * n);
  return { next, upTo, odds: (p) => next() < p, pick: (list) => list[upTo(list.length)] };
}

export function models() {
  const d = dice(7);
  const f32 = (x) => Number(Math.fround(x).toPrecision(8)) || (d.odds(0.5) ? 0 : -0);
  return Array.from({ length: 60 }, () => {
    const scored_at = START + d.upTo(3 * DAY);
    const items = {};
    for (let i = d.pick([0, 1, 4, 14, 30]); i > 0; i--) {
      const kind = d.pick(["app", "snippet", "file", "quicklink"]);
      const counts = [d.upTo(9), d.upTo(9), d.upTo(9), d.upTo(9)];
      const exec_count = counts.reduce((a, b) => a + b, 1);
      counts[0] += 1;
      items[`${kind}:${d.pick(["Notes", "Término", "日報", "Q & A", "standup"])} ${i}`] = {
        exec_count, last_used_ms: scored_at - d.upTo(20 * DAY), tod_counts: counts, dow_counts: [exec_count, 0], kind,
      };
    }
    const kind_counts = {};
    for (const s of Object.values(items)) kind_counts[s.kind] = (kind_counts[s.kind] ?? 0) + s.exec_count;
    const weights = FEATURES.map(() => (d.odds(0.3) ? (d.upTo(65) - 32) / 16 : f32((d.next() - 0.5) * 3)));
    const trained_at_ms = d.odds(0.1) ? 0 : scored_at - d.upTo(d.pick([1, 90, 2000, 20000])) * 60_000;
    return { scored_at, state: { weights, items, kind_counts, train_examples: d.pick([0, 1, 19, 20, 21, 4210]), last_event_ms: 0, trained_at_ms } };
  });
}

/** What `recommend.rs::status` makes of a model. */
export function statusOf({ state, scores }) {
  const top_items = Object.entries(state.items)
    .map(([key, s]) => ({ key, kind: s.kind, score: Number(scores[key]), exec_count: s.exec_count, last_used_ms: s.last_used_ms }))
    .sort((a, b) => b.score - a.score)
    .slice(0, 10);
  const { weights, train_examples, trained_at_ms, last_event_ms } = state;
  return { trained: train_examples >= 20, trained_at_ms, last_event_ms, train_examples, item_count: Object.keys(state.items).length, weights, feature_names: FEATURES, top_items };
}

export function config(d) {
  const flag = () => d.odds(0.5);
  const some = (list) => list.filter(() => d.odds(0.5));
  return {
    show_snippets_inline: flag(), show_quicklinks_inline: flag(), check_updates_on_launch: flag(),
    enable_recommendations: flag(), screenshot_dirs: some(["/Users/sam/Desktop", "~/Pictures/Screenshots", "/Volumes/Ñandú"]),
    backup: { enabled: flag(), include_analytics: flag(), remote: d.pick(["", "git@example.com:sam/backup.git"]), branch: d.pick(["main", "laptop"]) },
  };
}

/** Skips only what a named special case covers: there the old screen is wrong and the two must differ. */
export async function play(seed, pool, length) {
  const d = dice(seed);
  const s = new Session(config(d));
  const { old } = s;
  const on = (label) => old.find(label)?.getAttribute("aria-checked") === "true";
  const free = (label) => old.find(label)?.disabled === false;
  const why = () => d.pick(["disk full", "git push: rejected\nfetch first", "permission denied (os error 13)"]);
  let connected = false;
  let imported = 0;
  let typed = 0;

  const words = {
    "Screenshot folders": () => d.pick(["", " , ", `/tmp/${typed}`, ` ~/a ,, /b c/${typed},`, "/Users/sam/Desktop", `\u00a0/x/${typed}\u3000`]),
    "Remote URL": () => d.pick(["", `git@example.com:sam/${typed}.git`, ` https://example.com/${typed}.git `]),
    Branch: () => d.pick(["", " ", "main", `b${typed}`, ` b${typed} `]),
  };

  const mayFail = (c) => {
    if (c.name === "set_backup_remote") return connected && !s.pending("backup_status").length;
    if (Object.values(FIELDS).includes(c.name)) return true;
    if (c.name === "set_enable_recommendations" && (!old.root || !settled())) return false;
    if (c.mark) return c.mark === s.changes[groupOf(c)] && !(groupOf(c) === "backup" && s.pending("backup_status").length);
    return c.name !== "import_from_file" || imported === 0;
  };
  const settled = () => !old.find("Training…") && !old.find("Clearing…");

  const reply = async (c) => {
    if (c.name === "backup_status") s.changes.backup += 1;
    if (d.odds(0.25) && mayFail(c)) return s.fail(c, why());
    if (c.name === "recommend_status" || c.name === "recommend_train") {
      const m = d.pick(pool);
      return s.answer(c, m, statusOf(m));
    }
    if (c.name === "backup_status") {
      connected ||= d.odds(0.35);
      const n = () => d.pick([0, 0, 1, 2, 31]);
      const last = d.pick([null, 0, Date.now() - d.upTo(9 * DAY), Date.now() + 5000]);
      return s.answer(c, {
        initialized: connected, remote: null, branch: null, dirty_count: n(), ahead: n(), behind: n(), last_synced_ms: last, last_error: d.pick([null, "", "git push: no"]),
      });
    }
    if (c.name === "choose_files") {
      imported = 0;
      return s.answer(c, d.pick([null, [], ["/tmp/a.json"], ["/tmp/a.json", "/tmp/b ü.json", "/tmp/c.json"]]));
    }
    if (c.name === "import_from_file") {
      const n = { snippets: d.upTo(4), quicklinks: d.upTo(4), skipped: d.upTo(3) };
      imported += n.snippets + n.quicklinks;
      return s.answer(c, n);
    }
    if (c.name === "detect_raycast") return s.answer(c, d.pick([{ installed: true, path: "/Applications/Raycast.app" }, { installed: false, path: null }]));
    return s.answer(c, null);
  };
  // The model's answers come in order; every other answer comes whenever it likes.
  const answerable = () => {
    const model = s.pending(...MODEL);
    return s.pending().filter((c) => !model.includes(c) || c === model[0]);
  };

  const act = {
    async flip() {
      const label = d.pick(SWITCHES);
      if (!old.find(label) || (label === "Launch at login" && s.pending("enable", "disable").length) || (label === "Smart palette ranking" && !settled())) return;
      if (["Enable git backup", "Include analytics.jsonl"].includes(label) && s.pending("backup_status").length) return;
      await s.press(label);
      if (d.odds(0.3)) await s.press(d.pick(SWITCHES.slice(1, 3)));
    },
    async write() {
      const label = d.pick(Object.keys(words));
      if (!old.find(label) || (label !== "Screenshot folders" && s.pending("backup_status").length)) return;
      for (let i = d.upTo(3); i >= 0; i--) {
        typed += 1;
        await s.type(label, words[label]());
      }
      if (d.odds(0.5)) await s.leave();
    },
    async button() {
      const label = free("Connect") && d.odds(0.4) ? "Connect" : d.pick(["Retrain now", "Reset model", "Connect", "Connecting…", "Sync now", "Syncing…", "Pull", "Force push", "Pushing…", "Choose files…", "Importing…", "Open Raycast"]);
      if (!old.find(label) || (label === "Choose files…" && s.pending("choose_files").length)) return;
      if (label === "Force push" && free(label)) await s.forcePush(d.odds(0.6));
      else await s.press(label);
    },
    async answer() {
      const waiting = answerable();
      if (waiting.length) await reply(d.pick(waiting));
    },
    async wait() {
      s.wait(d.pick([1, 59_999, 61_000, 1_500_000, 3_700_000, 1.1 * DAY]));
    },
    async close() {
      if (s.typing) await s.leave();
      await s.close();
      while (answerable().length) await reply(d.pick(answerable()));
      await s.open(d.odds(0.5));
    },
  };
  const weights = { flip: 5, write: 5, button: 6, answer: 12, wait: 1, close: 0.5 };
  const bag = Object.entries(weights).flatMap(([k, n]) => Array(n * 2).fill(k));

  await s.open(d.odds(0.5));
  while (s.steps.length < length) await act[d.pick(bag)]();
  if (s.typing) await s.leave();
  while (answerable().length) await reply(d.pick(answerable()));
  await old.end();
  return s;
}
