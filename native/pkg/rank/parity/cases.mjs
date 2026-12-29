let state = 0x5eed1234;
export function random() {
  state = (state + 0x6d2b79f5) | 0;
  let t = Math.imul(state ^ (state >>> 15), 1 | state);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
export const int = (n) => Math.floor(random() * n);
export const pick = (list) => list[int(list.length)];
export const chance = (p) => random() < p;
const times = (n, make) => Array.from({ length: n }, (_, i) => make(i));

const WORDS = (
  "terminal browser calendar notes music photo editor mail maps clock server client docker compose build deploy " +
  "release invoice report budget travel recipe garden weather system settings display network sound keyboard mouse " +
  "printer battery storage search window left right maximize center snippet quick link clipboard history agent port " +
  "node vite react rust blood main feature branch review merge issue label project alpha beta gamma delta omega " +
  "Übersicht café naïve résumé façade jalapeño smörgåsbord Ångström coöperate Straße piñata déjà vu žluťoučký kůň " +
  "İstanbul ıspanak Łódź œuvre æther ðorn Ελλάδα οδυσσεύς ΟΔΥΣΣΕΥΣ Москва ёлка Ёлка 東京 日本 😀 🚀 👩‍💻 🇪🇸 👍🏽 ✨ ⚙️ ❤️ " +
  "e\u0301cole co\u0302te\u0301 cote coté côte côté Cote COTE resume Resume RESUME a A á Á ä b B ß ss SS ﬁle ① ½ ² " +
  "foo-bar foo_bar foo.bar foo/bar (draft) [wip] #42 @home $HOME 100% C++ C# v1.2.3 v1.10.0 1 2 10 02 & + — – … “quoted” ‘q’ «g» · • × ÷ = ~ ^ `code` " +
  "iTerm MacVim xcode Xcode XCODE gitHub GitHub github l10n i18n a11y"
).split(" ");

const word = () => pick(WORDS);
const phrase = (n) => times(n, word).join(chance(0.05) ? "  " : " ");
const recase = (s) => (chance(0.15) ? s.toUpperCase() : chance(0.2) ? s.replace(/^./u, (c) => c.toUpperCase()) : s);
const label = () => (chance(0.03) ? "" : chance(0.02) ? "  " : recase(phrase(1 + int(3))));
const slug = () => word().toLowerCase() + int(1000);
const path = () => "/" + times(1 + int(4), slug).join("/");
const url = () => `https://${slug()}.example.com${path()}`;
const prose = () => (chance(0.05) ? phrase(60 + int(60)) : phrase(1 + int(14)));

const MAKERS = {
  command: (i) => ({
    id: chance(0.3) ? `settings:pane.${i}` : `cmd.${i}`,
    name: label(),
    subtitle: chance(0.1) ? "" : phrase(2),
    ...(chance(0.3) ? { keyword: phrase(1 + int(3)).toLowerCase() } : {}),
  }),
  snippet: (i) => ({ id: `s${i}`, name: label(), text: prose(), ...(chance(0.5) ? { keyword: chance(0.1) ? "" : slug() } : {}) }),
  quicklink: (i) => ({ id: `q${i}`, name: label(), url: url(), ...(chance(0.5) ? { keyword: word() } : {}) }),
  app: (i) => {
    const name = label();
    return { name, path: `/Applications/${name}${i}.app` };
  },
  file: (i) => ({ path: `${path()}/${i}.txt`, name: `${phrase(1)}.txt` }),
  clipboard: (i) => ({ id: `c${i}`, text: prose() }),
  skill: (i) => ({ id: `k${i}`, name: slug(), description: prose(), path: `${path()}/${i}/SKILL.md` }),
};
const KINDS = Object.keys(MAKERS);
const COMMON = ["command", "app", "app", "snippet", "quicklink"];

const nameOf = (e) => e.name ?? e.text ?? "";
const entry = (kind, i) => ({ kind, ...MAKERS[kind](i) });

function typo(s) {
  const at = int(s.length);
  switch (int(4)) {
    case 0: return s.slice(0, at) + s.slice(at + 1);
    case 1: return s.slice(0, at) + pick([..."aeiourstlnéx"]) + s.slice(at);
    case 2: return s.slice(0, at) + pick([..."aeiourstlnéx"]) + s.slice(at + 1);
    default: return s.slice(0, at) + (s[at + 1] ?? "") + (s[at] ?? "") + s.slice(at + 2);
  }
}

const MATH = ["1+1", "2*(3+4)", "10% of 200", "sqrt(16)", "7/3", "2^10", "1,234 * 2", "12 =", "1/0", "max(1,2"];

function query(entries) {
  const source = entries.length ? nameOf(pick(entries)) || word() : word();
  const any = entries.length ? String(pick(Object.values(pick(entries)))) : phrase(3);
  const roll = random();
  if (roll < 0.05) return pick(["", " ", "   "]);
  if (roll < 0.15) return source.trim().slice(0, 1) || "a";
  if (roll < 0.27) return source.trim().slice(0, 2) || "ab";
  if (roll < 0.3) return pick([..."abcdefgiklmnoprstuvw"]) + pick([..."aeiou "]);
  if (roll < 0.5) return source.slice(0, 3 + int(6));
  if (roll < 0.62) return typo(source.slice(0, 4 + int(12)));
  if (roll < 0.72) return any.slice(int(any.length), int(any.length) + 3 + int(20));
  if (roll < 0.78) return word() + " " + word();
  if (roll < 0.86) return typo(any.repeat(chance(0.3) ? 3 : 1).slice(0, 25 + int(80)));
  if (roll < 0.9) return pick([32, 33, 40, 63, 64, 65, 96, 100, 129]) > 64 ? prose().slice(0, 129) : phrase(12).slice(0, pick([31, 32, 33, 63, 64, 65]));
  if (roll < 0.93) return `/${slug()}`;
  if (roll < 0.96) return pick(MATH);
  return `${pick(["", " ", "\t"])}${source.toUpperCase().slice(0, 5)}${pick(["", " "])}`;
}

export function rankCase(keys) {
  const size = chance(0.05) ? int(3) : chance(0.1) ? 400 : 20 + int(130);
  const entries = times(size, (i) => entry(chance(0.6) ? pick(COMMON) : pick(KINDS), i));
  if (size > 10) times(int(6), () => {
    const twin = pick(entries);
    const copy = entry(twin.kind, size + int(1e6));
    for (const field of ["name", "project", "title", "text", "keyword", "subtitle"]) if (field in twin) copy[field] = twin[field];
    entries.push(copy);
  });
  const files = times(chance(0.5) ? int(30) : 0, (i) => entry("file", i));
  const recents = {};
  const base = 1_790_000_000_000;
  if (entries.length) times(int(25), () => {
    recents[keys.entryKey(pick(entries))] = chance(0.03) ? 0 : base + int(12) * 1000;
  });
  const scores = {};
  if (entries.length && chance(0.4)) times(int(30), () => {
    scores[keys.recommenderKey(pick(entries)).toWellFormed()] = chance(0.2) ? 0.5 : Math.fround(random());
  });
  const filter = chance(0.75) ? null : chance(0.3) ? pick(["file", "clipboard"]) : pick(KINDS);
  return { entries, files, recents, scores, filter, query: query(entries).toWellFormed() };
}

const RARE = [..."İΣΑΣσςKÅẞßǅ𐐀𐐨𑢠🎉👩🏽‍💻\u00a0\u2028\u3000\u0085\ufeffi\u0307и\u0306l·"];

const plain = (query, entries, filter = null) => ({ entries, files: [], recents: {}, scores: {}, filter, query, before: [] });

// Names that differ only after a long shared start, where a mark may still change the letter before it.
function alikeCase() {
  const shared = "a".repeat(pick([62, 63, 64, 65, 300, 9000]));
  const ends = ["", "и", "и\u0306", "й", "иа", "и\u0306а", "И\u0306", "l", "l·", "l·l", "L·", "e", "é", "E", "e\u0301", "ea", "éa", " ", "z"];
  return plain("", times(12, (i) => ({ kind: "app", name: shared + pick(ends) + pick(["", "", "b", "É"]), path: `/${i}` })));
}

// The one place that fits has letters the query lacks, anywhere in the text; a row that is missing shows it was not found.
function plantedCase() {
  const query = "xyzwvutsr".slice(0, 3 + int(7));
  const entries = times(2, (i) => {
    const cut = 1 + int(query.length - 1);
    const planted = query.slice(0, cut) + "qq".slice(0, 1 + int(Math.floor(query.length * 0.35))) + query.slice(cut);
    const text = times(260 + int(500), () => pick([..."mnop "])).join("");
    const at = int(text.length);
    return { kind: "clipboard", id: `${i}`, text: text.slice(0, at) + planted + text.slice(at) };
  });
  return plain(query, entries, "clipboard");
}

// Past 256 units a text is searched another way, so these are long, partly alike and typed letter by letter into one list.
export function longCase(keys) {
  if (chance(0.15)) return alikeCase();
  if (chance(0.4)) return plantedCase();
  const text = () => {
    const most = chance(0.05) ? 9000 : 60 + int(700);
    let s = phrase(40 + int(20));
    while (s.length < most) s += pick([" ", " ", " ", "\n", "\u00a0"]) + (chance(0.1) ? times(1 + int(4), () => pick(RARE)).join("") : recase(word()));
    return s;
  };
  const texts = times(2 + int(5), text);
  if (chance(0.5)) times(3, () => {
    const twin = pick(texts);
    const at = int(twin.length);
    texts.push((twin.slice(0, at) + pick([word(), "é", "E", "и\u0306", " ", ""]) + twin.slice(at + int(2))).toWellFormed());
  });
  const kind = pick(["clipboard", "clipboard", "snippet", "skill", "app"]);
  const entries = texts.map((long, i) => {
    const e = entry(kind, i);
    for (const field of ["text", "description"]) if (field in e) e[field] = long;
    if (chance(0.2)) for (const field of ["name", "keyword"]) if (field in e) e[field] = pick(texts);
    return e;
  });
  const from = pick(texts);
  const at = int(from.length);
  const part = from.slice(at, at + pick([1, 2, 2 + int(12), 20 + int(50)]));
  const typed = pick([part, part, typo(part), typo(typo(part)), pick(RARE), word().slice(0, 2), prose().slice(0, 90), from]).toWellFormed();
  const recents = Object.fromEntries(times(int(3), () => [keys.entryKey(pick(entries)), 1_790_000_000_000 + int(9)]));
  const before = [typed.slice(0, -2), typed.slice(0, -1)].map((s) => s.toWellFormed());
  return { entries, files: [], recents, scores: {}, filter: chance(0.5) ? kind : null, query: typed, before };
}

export function collationCase() {
  const letters = [..."aAàÀâäæbBßcCçdDðeEéÈêëfFgğhHiIíİıjJkKlŁłmMnNñoOóöøœpPqrRsSšŞtTþuUüvwxXyYýzZžαΑάβγΓσςжЖёиИйЙ東京あア"];
  const marks = [..." -_.,:;!?'\"()[]{}@*/\\&#%`^+<>=|~$0123456789¼²…—“”‘’«»•·©®™€£¥→⌘⇧★☂😀🎉🚀👍🏽‍️\u0301\u0306\u0308\u00ad"];
  const name = () => times(1 + int(5), () => pick(chance(0.6) ? letters : marks)).join("").toWellFormed();
  const entries = times(24, (i) => ({ kind: "app", name: name(), path: `/${i}` }));
  return { entries, files: [], recents: {}, scores: {}, filter: null, query: "" };
}

const NUMBERS = ["0", "1", "2", "3", "7", "10", "12", "16", "45", "99", "100", "1000", "0.5", "1.5", "2.25", ".75", "3.", "1,000", "1,234,567", "12,34", "007", "123456789", "1234567890", "9007199254740993", "1.e+5", "0.000001", "1e5"];
const NAMES = ["abs", "ceil", "floor", "round", "sqrt", "log", "log2", "log10", "exp", "sin", "cos", "tan", "min", "max", "pow"];
const OPERATORS = ["+", "-", "*", "/", "^", " + ", " - ", " * ", " / ", " x ", "x", " × ", "**", "--", "++", " - -"];

function expression(depth) {
  const roll = random();
  if (depth === 0 || roll < 0.3) return chance(0.12) ? pick(["pi", "PI", "e", "E"]) : chance(0.2) ? String(int(1e6) / pick([1, 10, 1000])) : pick(NUMBERS);
  if (roll < 0.65) return expression(depth - 1) + pick(OPERATORS) + expression(depth - 1);
  if (roll < 0.75) return `(${expression(depth - 1)})`;
  if (roll < 0.8) return `-${expression(depth - 1)}`;
  if (roll < 0.86) return `${expression(depth - 1)}%${pick(["", " of ", " out of ", "of ", " OF "])}${chance(0.6) ? expression(depth - 1) : ""}`;
  return `${pick(NAMES)}(${times(chance(0.6) ? 1 : int(4), () => expression(depth - 1)).join(pick([",", ", "]))})`;
}

export function calcCase() {
  const roll = random();
  const body = expression(1 + int(3));
  if (roll < 0.06) return pick(["what is ", "What's ", "whats ", "calc ", "CALCULATE ", "= ", "calculate", "what is"]) + body;
  if (roll < 0.12) return body + pick(["=", " =", " = ", "==", " ="]);
  if (roll < 0.3) return typo(body);
  if (roll < 0.36) return phrase(1 + int(3));
  if (roll < 0.4) return times(1 + int(9), () => pick([..."0123456789.+-*/(),^% exepi"])).join("");
  if (roll < 0.42) return body.repeat(30).slice(0, 195 + int(12));
  if (roll < 0.44) return pick(["", " ", "/* 1 */ 2+3", "1//2", "pi++", "++pi*2", "--(e)", "(pi)++ + pi", "(abs)(-4)", "1)+(2", "max()", "min()", "2(3)", "-2^2", "(-2)^2", "10^20", "2^0.5*10^10", "1/3*10^10", "0*-1", "round(-0.4)", "round(-2.5)", "max(1,2,)", "max(,)", "1.5.e,2", "(2).pi.e,3", "abs.e-1,4", "1.5.e(2),5", "2 .5,6", "10^-10/3", "2^1024", "1\u00a0+\u00a01"]);
  return body;
}

export function fileQueryCase() {
  const token = () => pick([word, word, () => ":" + pick(["png", "PNG", "newest", "img", "image", "Image", "pdf", "mp4", "", "é", "a-b", ":x", "7z"])])();
  return (chance(0.2) ? pick(["/", " /", "//", "/ "]) : "") + times(int(5), token).join(pick([" ", "  ", "\t", "\u00a0"])) + pick(["", "", " "]);
}

export function recentsCase() {
  const recents = Object.fromEntries(times(int(26), () => [`app:/${int(60)}`, 1_790_000_000_000 + int(40)]));
  return { recents, key: `app:/${int(60)}`, now_ms: 1_790_000_000_000 + int(60) };
}

export function trainCase() {
  const items = times(1 + int(14), () => ({ kind: pick(["app", "app", "snippet", "quicklink", "github_pr", "command", "clipboard", ""]), name: word() }));
  let ts = 1_750_000_000_000 + int(1e10);
  const lines = times(chance(0.2) ? int(20) : 20 + int(300), () => {
    ts += int(pick([1000, 600_000, 7_200_000, 90_000_000]));
    if (chance(0.03)) return pick(["", "not json", "{}", "[]", '{"ts":1}', '{"kind":"execute"}', '{"ts":5,"kind":"execute","data":null}']);
    const data = { ...pick(items), success: !chance(0.1), q: word() };
    if (chance(0.02)) delete data.name;
    return JSON.stringify({ ts: chance(0.03) ? pick([ts - 5_000_000, ts + 0.5, -1, "x"]) : ts, session_id: "s", kind: chance(0.1) ? "open" : "execute", data });
  });
  return { log: lines.join("\n"), now_ms: ts + 1000, score_at_ms: ts + int(pick([1, 3_600_000, 900_000_000])) };
}
