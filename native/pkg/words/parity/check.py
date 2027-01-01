"""Fails unless the catalogue holds every text of the source, once, and each translation keeps the places and the keys of the English."""
import re
import sys
from pathlib import Path

NATIVE = Path(__file__).resolve().parents[3]
STRING = r'"((?:[^"\\]|\\.)*)"'
# A call with a text from elsewhere: the file, what stands in the call, and where its texts are.
TABLES = {
    ("pkg/launcher/commands.blood", "c.1"): [("pkg/launcher/commands.blood", rf'^    \("[a-z_.]+", {STRING}')],
    ("pkg/launcher/commands.blood", "p.1"): [("pkg/launcher/commands.blood", rf'^    \("com\.apple\.[^"]+", {STRING}')],
    ("pkg/launcher/commands.blood", "c.2"): [("pkg/launcher/commands.blood", rf'^    \("[a-z_.]+", "[^"]*", {STRING}')],
    ("pkg/backup/messages.blood", "text"): [("pkg/backup/messages.blood", rf'^priv const [A-Z_0-9]+: str = {STRING}')],
    ("pkg/preferences/screen.blood", "name"): [("pkg/look/colors.blood", r'^pub const THEME_NAMES: .*?= \[(.*)\]$')],
    ("pkg/reports/help.blood", "g.title"): [("pkg/reports/help.blood", rf'\btitle: {STRING}')],
    ("pkg/reports/help.blood", "g.blurb"): [("pkg/reports/help.blood", rf'\bblurb: {STRING}')],
    ("pkg/reports/help.blood", "f.name"): [("pkg/reports/help.blood", rf'\bname: {STRING}')],
    ("pkg/reports/help.blood", "f.description"): [("pkg/reports/help.blood", rf'\bdescription: {STRING}')],
    ("pkg/monitor/text.blood", "UNITS[i]"): [("pkg/monitor/text.blood", r'^const UNITS: .*?= \[(.*)\]$')],
    ("pkg/migrate/migrate.blood", "reason"): [("pkg/migrate/migrate.blood", r'for reason in \[(.*)\]')],
    ("pkg/migrate/migrate.blood", "p.why"): [("pkg/migrate/copy.blood", rf'\b(?:problem\(mut c, .*|set_aside\(name), {STRING}\)'), ("pkg/migrate/web.blood", rf'\bwhy: {STRING}'), ("pkg/migrate/web.blood", rf'\bproblem\(mut c, .*, {STRING}\)')],
    ("pkg/monitor/draw.blood", "m.sort_title()"): [("pkg/monitor/monitor.blood", rf'sort_title\(.*\{{ {STRING} \}} else'), ("pkg/monitor/monitor.blood", rf'sort_title\(.*else \{{ {STRING} \}}')],
    ("pkg/monitor/monitor.blood", "english"): [("pkg/monitor/monitor.blood", rf'\badd\(mut out, m\.lang, \.\w+, {STRING}')],
}
KEYS = "⌘⇧⌥⌃⌫⎋⇥↵↑↓←→✓⚠🔒"
faults = []


def unescaped(s):
    s = re.sub(r"\\u\{([0-9a-fA-F]+)\}", lambda m: chr(int(m[1], 16)), s)
    return s.replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")


def arguments(text, at):
    """The arguments of the call whose bracket opens before `at`."""
    out, start, depth, i = [], at, 0, at
    while True:
        c = text[i]
        if c == '"':
            i = re.compile(STRING).match(text, i).end()
            continue
        if c in "([{":
            depth += 1
        elif depth == 0 and c in "),":
            out.append(text[start:i].strip())
            start = i + 1
            if c == ")":
                return out
        elif c in ")]}":
            depth -= 1
        i += 1


def texts_of(file, pattern):
    found = []
    for m in re.finditer(pattern, (NATIVE / file).read_text(), re.M):
        found += re.findall(STRING, m[1]) if '", "' in m[1] else [m[1].strip('"')]
    if not found:
        faults.append(f"{file}: nothing matches {pattern}")
    # A reason with a value in it is translated by the table of its beginnings.
    return [unescaped(t) for t in found if t and "$" not in t]


sources = [f for f in sorted(NATIVE.rglob("*.blood")) if not {"parity", "check"} & set(f.parts) and ".blood" not in f.parts and "pkg/words" not in str(f)]
# The one text that `words.command` adds.
used, tables = {"Lock Screen (command)": "pkg/words/words.blood"}, set()
for f in sources:
    text, name = f.read_text(), str(f.relative_to(NATIVE))
    for m in re.finditer(r"\bwords\.(tr|fill|count|command|said)\(", text):
        where = f"{name}:{text.count(chr(10), 0, m.start()) + 1}"
        args = arguments(text, m.end())
        for a in {"count": args[2:4], "said": args[:1]}.get(m[1], args[1:2]):
            if re.fullmatch(STRING, a):
                used.setdefault(unescaped(a[1:-1]), where)
            elif (name, a) in TABLES:
                tables.add((name, a))
            else:
                faults.append(f"{where}: `{a}` is no text. Write the text in the call, or add its table to TABLES in {Path(__file__).name}")
for place, where in TABLES.items():
    if place not in tables:
        faults.append(f"{place[0]}: no call uses `{place[1]}` any more; remove it from TABLES")
    for file, pattern in where:
        for t in texts_of(file, pattern):
            used.setdefault(t, file)

rows = []
catalog = (NATIVE / "pkg/words/catalog.blood").read_text()
for m in re.finditer(rf"^    \({STRING}, \[(.*)\]\),$", catalog, re.M):
    rows.append((unescaped(m[1]), [unescaped(t) for t in re.findall(STRING, m[2])]))
keys = [k for k, _ in rows]
if keys != sorted(set(keys), key=str.encode):
    faults.append("catalog.blood: the English texts are not in the order of their bytes, or one stands there twice")
faults += [f"{where}: not in catalog.blood: {k!r}" for k, where in used.items() if k not in keys]
faults += [f"catalog.blood: no source uses {k!r}" for k in keys if k not in used]
for english, said in rows:
    for t in said:
        same = all(sorted(re.findall(p, english)) == sorted(re.findall(p, t)) for p in (r"\{\w+\}", r"`[^`]*`", r"\n", f"[{KEYS}]"))
        if not same or not t.strip() or t != t.strip() or re.search("[\u00ad\u200b]", t):
            faults.append(f"catalog.blood: {t!r} does not hold what {english!r} holds, or has a space or a hidden sign too many")
print("\n".join(faults) or f"{len(rows)} texts in {len(rows[0][1]) + 1} languages, faults: 0")
sys.exit(bool(faults))
