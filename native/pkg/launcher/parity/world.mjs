export class Random {
  constructor(seed) {
    this.state = seed * 0x9e3779b1;
  }
  next() {
    this.state = (this.state + 0x6d2b79f5) | 0;
    let t = Math.imul(this.state ^ (this.state >>> 15), 1 | this.state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  int(n) { return Math.floor(this.next() * n); }
  pick(list) { return list[this.int(list.length)]; }
  chance(p) { return this.next() < p; }
  times(n, make) { return Array.from({ length: n }, (_, i) => make(i)); }
  weighted(table) {
    let left = this.next() * Object.values(table).reduce((a, b) => a + b, 0);
    for (const [key, weight] of Object.entries(table)) if ((left -= weight) < 0) return key;
    return Object.keys(table)[0];
  }
}

const WORDS = "terminal browser calendar notes music photo editor mail maps clock server client build deploy release invoice report budget travel recipe garden weather agent port alpha beta gamma quick window display".split(" ");
const ODD = ["é", "Übersicht", "naïve", "Ελλάδα", "ΟΔΥΣΣΕΥΣ", "Москва", "東京", "日本", "😀", "👩‍💻", "👍🏽", "e\u0301cole", "İstanbul", "ß", "“quoted”", "a\u00a0b", "ﬁle"];
const EXTS = ["pdf", "txt", "tsx", "md", "json", "zip", "xlsx", ""];

// Every name starts with its own word and number, so no two languages or libraries can order them differently.
export class World {
  constructor(r, now) {
    this.r = r;
    this.now = now;
    this.made = 0;
    this.snippets = r.times(r.int(9), () => this.snippet());
    this.quicklinks = r.times(r.int(9), () => this.quicklink());
    this.apps = r.times(r.int(30), () => this.app());
    this.clipboard = r.times(r.int(12), () => this.clip());
    this.settings = { show_snippets: r.chance(0.8), show_quicklinks: r.chance(0.8), recommend: r.chance(0.15) };
  }

  word() { return this.r.pick(WORDS); }

  name(most = 2) {
    const { r } = this;
    const first = this.word();
    const rest = r.times(r.int(most + 1), () => (r.chance(0.35) ? r.pick(ODD) : this.word()));
    return [r.chance(0.5) ? first[0].toUpperCase() + first.slice(1) : first, ++this.made, ...rest].join(" ");
  }

  time() { return new Date(this.now - this.r.pick([900, 45_000, 3_000_000, 80_000_000, 900_000_000]) * this.r.next()).toISOString(); }

  item(more) {
    const time = this.time();
    return { id: `id-${++this.made}`, name: this.name(), ...(this.r.chance(0.5) ? { keyword: `${this.word().slice(0, 3)}${this.made}` } : {}), created_at: time, updated_at: time, deleted: false, rev: 1, ...more };
  }

  snippet() {
    const { r } = this;
    return this.item({ text: r.times(1 + r.int(20), () => (r.chance(0.2) ? r.pick(ODD) : this.word())).join(r.pick([" ", "\n"])), sensitive: r.chance(0.2) });
  }

  quicklink() {
    const { r } = this;
    const holes = r.pick(["", "", "?q={query}", "?q={query}&in={place ü}&again={query}", "/{}/{a}"]);
    return this.item({ url: `https://${this.word()}.example.com/${this.made}${holes}`, open_in: r.pick(["default_browser", "chrome", "safari"]) });
  }

  app() {
    const name = this.name(1);
    return { name, path: `/Applications/${name}.app` };
  }

  clip() {
    const { r } = this;
    const text = r.weighted({ short: 6, long: 2, lines: 2, blank: 0.5 });
    const words = (n) => r.times(n, () => (r.chance(0.25) ? r.pick(ODD) : this.word())).join(" ");
    const body = { short: () => this.name(4), long: () => `${this.name()} ${words(10 + r.int(30))}`, lines: () => `  ${this.name()}\n\t${words(3)} \r\n `, blank: () => " \n " }[text]();
    return { id: `clip-${++this.made}`, text: body, copied_at: this.time(), char_count: [...body].length };
  }

  file(name = this.name()) {
    const { r } = this;
    const is_dir = r.chance(0.15);
    const is_image = !is_dir && r.chance(0.35);
    const ext = is_dir ? "" : is_image ? r.pick(["png", "jpg", "heic"]) : r.pick(EXTS);
    const size = r.pick([r.int(2000), r.int(5_000_000), r.int(2 ** 31), r.int(2 ** 31) * 5000, 1023, 1024, 1_048_575, 1_048_576, 1_073_741_823, 1_073_741_824, 1_100_000, 1536]);
    const file = ext ? `${name}.${ext}` : name;
    return { path: `/Users/someone/${++this.made}/${file}`, name: file, parent: `~/${this.made}`, size, modified_at: Date.parse(this.time()), is_image, is_dir, ext };
  }

  screenshot() {
    const image = this.r.chance(0.75);
    return { ...this.file(), is_dir: false, is_image: image, ext: image ? "png" : "mov" };
  }

  skill() {
    const { r } = this;
    const name = this.name(1);
    return { id: `user:${++this.made}`, name, description: r.chance(0.2) ? "" : this.name(5), path: `/Users/someone/.claude/skills/${this.made}/SKILL.md`, source: r.pick(["user", "user", "tools"]), size: 5, modified_at: 5 };
  }

  change() {
    const { r } = this;
    for (const [list, make] of [["snippets", "snippet"], ["quicklinks", "quicklink"], ["apps", "app"]]) {
      if (r.chance(0.3)) this[list] = [...this[list], this[make]()];
      if (r.chance(0.3)) this[list] = this[list].filter(() => r.chance(0.8));
      if (r.chance(0.2)) this[list] = this[list].map((x) => (r.chance(0.2) && list !== "apps" ? { ...x, name: this.name() } : x));
    }
    if (r.chance(0.1)) this.settings = { ...this.settings, show_snippets: r.chance(0.7), show_quicklinks: r.chance(0.7) };
  }

  copy() { this.clipboard = [this.clip(), ...this.clipboard]; }

  palette() {
    const kind = (name, list) => list.map((x) => ({ kind: name, ...x }));
    return [
      ...kind("command", this.commands),
      ...kind("snippet", this.snippets),
      ...kind("quicklink", this.quicklinks),
      ...kind("app", this.apps),
    ];
  }

  config() {
    return {
      show_snippets_inline: this.settings.show_snippets, show_quicklinks_inline: this.settings.show_quicklinks,
      screenshot_dirs: [], check_updates_on_launch: true, enable_recommendations: this.settings.recommend,
    };
  }
}
