const WORDS = ["Mail", "sig", "café", "héllo wörld", "a", "x y", "Ω", "one [two] {three}", "1/2"];
const SECRETS = ["s3cret-alpha", "s3cret beta", "tök3n-gamma"];
const LINKS = ["https://example.com/?q={query}", "HTTP://EXAMPLE.COM", "www.example.org", "example.net", "ftp://example.com"];
const KEYWORDS = ["sig", " pad ", "  ", "ñ"];
const FAILURES = ["disk is full", "no item 7"];
const TIME = "2026-01-01T00:00:00Z";

function random(seed) {
  let s = seed;
  const next = () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const upTo = (n) => Math.floor(next() * n);
  return { upTo, pick: (list) => list[upTo(list.length)], chance: (p) => next() < p };
}

const maybe = (r, p, extra) => (r.chance(p) ? extra : {});

function opening(r) {
  const how = r.upTo(4);
  if (how < 2) return { create: how ? "snippet" : "quicklink" };
  const item = { id: `id-${r.upTo(9)}`, name: r.pick(WORDS), created_at: TIME, updated_at: TIME, ...maybe(r, 0.6, { keyword: r.pick(KEYWORDS) }) };
  if (how === 2) return { item: { ...item, kind: "snippet", text: r.pick(SECRETS), ...maybe(r, 0.6, { sensitive: r.chance(0.7) }) } };
  return { item: { ...item, kind: "quicklink", url: r.pick(LINKS), open_in: r.pick(["default_browser", "chrome", "safari"]) } };
}

function operation(r) {
  const at = () => r.upTo(40);
  const word = () => r.pick([...WORDS, ...SECRETS, ...LINKS]);
  const kinds = [
    [6, () => ({ op: "click", on: r.pick(["name", "text", "url", "keyword"]) })],
    [3, () => ({ op: "click", on: r.pick(["snippet", "quicklink"]) })],
    [4, () => ({ op: "click", on: r.pick(["sensitive", "sensitive", "peek"]) })],
    [2, () => ({ op: "click", on: r.pick(["name label", "text label", "url label", "keyword label"]) })],
    [2, () => ({ op: "choose", choice: r.upTo(3) })],
    [10, () => ({ op: "type", from: at(), to: at(), text: word() })],
    [3, () => ({ op: "type", from: 0, to: 1000, text: r.pick([" ", "x", word()]) })],
    [3, () => ({ op: "erase", from: at(), to: at(), key: r.pick(["Backspace", "Delete"]) })],
    [2, () => ({ op: "erase", from: 0, to: 1000, key: "Backspace" })],
    [2, () => ({ op: "newline", from: at(), to: at() })],
    [2, () => ({ op: "paste", from: at(), to: at(), text: word() })],
    [6, () => ({ op: "tab", back: r.chance(0.35) })],
    [2, () => ({ op: "space" })],
    [5, () => ({ op: "save", mod: r.pick(["Meta", "Control"]) })],
    [5, () => ({ op: "delete", key: r.pick(["Backspace", "Delete"]) })],
    [1, () => ({ op: "escape" })],
    [3, () => ({ op: "wait", ms: r.pick([500, 2000, 4100, 6100]) })],
    [2, () => ({ op: "clipboard", text: r.pick(["", ...WORDS, ...LINKS]) })],
    [4, () => ({ op: "reply", ...maybe(r, 0.75, { error: r.pick(FAILURES) }) })],
  ];
  let left = r.upTo(kinds.reduce((sum, [weight]) => sum + weight, 0));
  return kinds.find(([weight]) => (left -= weight) < 0)[1]();
}

export function session(seed) {
  const r = random(seed);
  const ops = Array.from({ length: 12 + r.upTo(24) }, () => operation(r));
  return { ...opening(r), clipboard: r.pick(["", ...WORDS, ...LINKS]), ops };
}
