import datetime
import re
import subprocess
import sys
import zoneinfo
from collections import Counter
from pathlib import Path

import exact
import places
from queries import generated

HERE = Path(__file__).resolve().parent
WORK = HERE / ".build"
OURS, THEIRS = sys.argv[1:3]
FILES = Path("/usr/share/zoneinfo")
FIELD = "\x1f"
HSL = r"hsla?\([^)]*\)"
# From here on the city table and the zone database agree everywhere; before it Vancouver, Edmonton and Casablanca still changed their clocks.
CITIES_FROM, CITIES_TO = 1_793_600_000, 2_100_000_000
KINDS = {"World Clock": "WorldClock", "Time Zone": "TimeZone"}


def run(program, name, rows):
    path = WORK / name
    path.write_text("".join("\t".join(row) + "\n" for row in rows))
    out = subprocess.run([program, path], capture_output=True, text=True, check=True).stdout.split("\n")[:-1]
    assert len(out) == len(rows), f"{program} answered {len(out)} of {len(rows)}"
    return out


def offset(zone, instant):
    if "/" not in zone:
        return zone
    return str(int(datetime.datetime.fromtimestamp(instant, zoneinfo.ZoneInfo(zone)).utcoffset().total_seconds()))


def escaped(text):
    return text.replace("\\", "\\\\")


def read_theirs(line):
    color, date, total, conversion, _ = line.split("\t")
    if color:
        _, display, copy, detail, _ = color.split(FIELD)
        return ("Contrast" if " on " in detail else "Color", display, copy, detail)
    if date:
        _, display, copy, detail, kind = date.split(FIELD)
        return (KINDS.get(kind, kind), display, copy, detail)
    if total:
        _, display, copy, _, _ = total.split(FIELD)
        return ("Sum", display, copy, "")
    if conversion:
        _, display, copy, detail, kind, note = conversion.split(FIELD)
        if kind == "Convert":
            return ("Conversion", display, copy, detail + ("  ·  " + note if note else ""))
    return None


def switchblade(cases):
    rows = [[c[0], offset(c[1], int(c[0])), "-", *c[2:], escaped(q)] for c, q in cases]
    out = run(THEIRS, "theirs.tsv", rows)
    for row, line, (c, _) in zip(rows, out, cases):
        target = line.rsplit("\t", 1)[1]
        if "/" in c[1] and target and -6e10 < int(target) < 2.5e11:
            row[2] = offset(c[1], int(target))
    return [read_theirs(line) for line in run(THEIRS, "theirs.tsv", rows)]


def answers(cases):
    zone = lambda name: str(FILES / name) if "/" in name else name
    out = run(OURS, "ours.tsv", [[c[0], zone(c[1]), *c[2:], escaped(q)] for c, q in cases])
    return [(f[0], f[1], f[2], f[4]) if len(f := line.split(FIELD)) == 5 else None for line in out]


def read_cases():
    lines = (HERE / "cases.tsv").read_text().splitlines()
    rows = [line.split("\t") for line in lines]
    return [((*r[:5],), r[5].replace("\\t", "\t").replace("\\n", "\n").replace("\\\\", "\\")) for r in rows], [tuple(r[6:]) if r[6] else None for r in rows]


def judged(query, theirs, ours, labels):
    if query == "time in cairo" and " 2022" in theirs[2]:
        return "Egypt before 2023"
    if theirs and not ours and re.match(r"\s*[A-Za-z]+['’]", query):
        return "an apostrophe inside the first word"
    if ours and not theirs and ours[0] == "Timestamp" and re.search(r"\d[ tT]? +\d", query):
        return "two blanks inside an ISO time"
    if not ours or not theirs or ours[0] != theirs[0]:
        return "open"
    if ours[0] == "Color" and exact.shown_hsl(ours[3]) == exact.hsl(ours[3]) and re.sub(HSL, "", ours[3]) == re.sub(HSL, "", theirs[3]):
        return "hsl() text rounded down"
    if ours[0] == "Sum" and re.search(r"%|mod", query.lower()) and re.search(r"sin|cos|tan|e|pi|π|sqrt|cbrt|log|ln", query.lower()):
        return "remainder of a rounded function value"
    if ours[0] == "Conversion":
        wants = [exact.conversion(query, ours, labels), exact.adjusted(query, ours)]
        knots = "kt" in ours[1] + ours[3]
        if (ours[2], ours[3].split(" ")[0]) in wants:
            return "knot" if knots else "last decimal of a conversion"
        if all(exact.agree(a, b, 9 if knots else 15) for a, b in zip(ours[1:], theirs[1:])):
            return "knot" if knots else "past 15 digits"
    return "open"


def check_units(cases, ours, labels):
    checked, wrong = 0, []
    for (_, q), o in zip(cases, ours):
        if o and o[0] == "Conversion" and (m := re.fullmatch(r"[\d.,e+-]+ ?([a-z/ ]+) to [a-z/ ]+", q)) and m[1] in labels:
            want = exact.conversion(q, o, labels)
            if want and None not in want:
                checked += 1
                if (o[2], o[3].split(" ")[0]) != want and not (exact.agree(o[2], want[0]) and exact.agree(o[3].split(" ")[0], want[1])):
                    wrong.append((q, o, want))
    return checked, wrong


def main():
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    cases, recorded = read_cases()
    words = [w for w in Path("/usr/share/dict/words").read_text().split() if w.isascii()]
    made, spellings = generated(Path(sys.argv[3]), words, seed, cases)
    made = list(dict.fromkeys(cases + made))
    theirs, ours = switchblade(made), answers(made)
    moved = [(q, r, t) for (_, q), r, t in zip(cases, recorded, switchblade(cases)) if r != t]
    bad = [(c, q, t, o) for (c, q), t, o in zip(made, theirs, ours) if t != o]
    labels = {}
    for (_, q), o in zip(made, ours):
        if o and o[0] == "Conversion" and (m := re.fullmatch(r"[\d.,e+-]+ ([a-z/ ]+) to [a-z/ ]+", q)):
            labels.setdefault(m[1], o[3].split(" ", 1)[1].split("  ")[0])
    reasons = [judged(q, t, o, labels) for _, q, t, o in bad]
    (WORK / "differences.txt").write_text("".join(f"{reason}: {q!r} {' '.join(c)}\n   theirs {t}\n   ours   {o}\n" for reason, (c, q, t, o) in sorted(zip(reasons, bad), key=lambda x: x[0])))
    units, wrong_units = check_units(made, ours, labels)
    zones, wrong_zones = places.local_zones(answers, seed)
    clocks, wrong_clocks, unknown = places.cities(answers, spellings, CITIES_FROM, CITIES_TO)

    print(f"{len(cases)} recorded cases, {len(made)} queries in all:", dict(Counter(t[0] if t else "no answer" for t in theirs)))
    print(f"{len(bad)} differences:", dict(Counter(reasons)), "in", WORK / "differences.txt")
    print(f"{units} conversions against published factors, {len(wrong_units)} wrong")
    print(f"{zones} instants in zone files against Python's zoneinfo, {len(wrong_zones)} wrong")
    print(f"{clocks} city clocks {CITIES_FROM}-{CITIES_TO}, {len(wrong_clocks)} wrong, no zone known for {unknown}")
    failed = [("open", b) for b, reason in zip(bad, reasons) if reason == "open"] + [("recorded", m) for m in moved]
    failed += [("unit", w) for w in wrong_units] + [("zone", w) for w in wrong_zones] + [("city", w) for w in wrong_clocks] + [("city", w) for w in unknown]
    for what, found in failed[:40]:
        print(what, *found, sep="\n   ")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
