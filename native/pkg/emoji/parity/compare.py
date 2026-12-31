import collections
import os
import pathlib
import subprocess
import sys

sys.dont_write_bytecode = True

import cases
import mutants
import own
import qualify
from reference import build, dump_theirs
from table import fixed, generate

HERE = pathlib.Path(__file__).resolve().parent


def run(command):
    done = subprocess.run(command, capture_output=True)
    lines = done.stdout.decode("utf-8", "replace").split("\n")[:-1]
    if done.returncode:
        lines.append(f"<exit {done.returncode}: {done.stderr.decode(errors='replace')[-300:]}>")
    return lines


def our_entries(ours, work):
    script = work / "names.txt"
    script.write_text("reset\nnames\n")
    names = run([ours, str(script)])[1]
    return {e.split("/")[0] for e in names.split(";") if e}


def fix_list(repo, blood28, work, ours):
    rows = dump_theirs(repo, blood28, work / "dump")
    mine = our_entries(ours, work)
    emoji = mine | {r[2] for r in rows if r[0] == "Unicode Symbols"}
    rows_fixed, respelled, dropped = fixed(rows, emoji)
    lines = [f"respell\t{a}\t{b}" for a, b in respelled] + [f"drop\t{g}" for g in dropped]
    return rows_fixed, "\n".join(lines) + "\n", respelled, dropped


def differences(script, ours, theirs, fixes, work):
    path = work / "script.txt"
    path.write_text(script.text(), encoding="utf-8")
    a, b = run([ours, str(path)]), run([theirs, str(path), str(fixes)])
    found = [(script.lines[i], a[i] if i < len(a) else "<none>", b[i] if i < len(b) else "<none>")
             for i in range(len(script.lines)) if i >= len(a) or i >= len(b) or a[i] != b[i]]
    return found


def show(found, limit=5):
    for line, a, b in found[:limit]:
        x, y = a.split(" "), b.split(" ")
        at = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
        print(f"    {line[:80]!r}\n      ours   [{at}] {' '.join(x[at:at + 6])[:160]}\n      theirs [{at}] {' '.join(y[at:at + 6])[:160]}")


def selector_query(line, respelled):
    parts = line.split("\t")
    return parts[0] in ("search", "grid") and parts[1].strip() in {old for old, _ in respelled}


def explained(line, ours, theirs, respelled, dropped):
    new = dict(respelled)
    kept = []
    for token in theirs.split(" "):
        glyph, sign, score = token.rpartition("=")
        if sign and glyph in dropped:
            continue
        kept.append(f"{new.get(glyph, glyph)}={score}" if sign else token)
    normal = " ".join(kept)
    if normal == ours:
        return "respelled or dropped entry"
    a, b = [t for t in ours.split(" ") if t], [t for t in normal.split(" ") if t]
    parts = line.split("\t")
    if parts[0] == "search" and a[:len(b)] == b and len(a) <= int(parts[3]):
        return "place freed by a dropped entry"
    if parts[0] in ("search", "grid") and parts[1].strip() in {new for _, new in respelled}:
        return "query typed as the respelled glyph"
    return None


def main(repo, blood28, ours, work, seed):
    work = pathlib.Path(work)
    work.mkdir(parents=True, exist_ok=True)
    theirs = build(repo, blood28, work / "theirs", (HERE / "driver.blood.in").read_text(), "driver").resolve()
    rows, fixes, respelled, dropped = fix_list(repo, blood28, work, ours)
    fixes_file, none_file = work / "fixes.txt", work / "none.txt"
    fixes_file.write_text(fixes, encoding="utf-8")
    none_file.write_text("", encoding="utf-8")
    print(f"catalogue: {len(rows)} entries; {len(respelled)} respelled and {len(dropped)} dropped against theirs")
    catalogue = [[r[2], r[3], r[6], r[7]] for r in rows]
    suites = {
        "searches": cases.searches(seed, catalogue, 8000),
        "sessions": cases.sessions(seed + 1, catalogue, 120, 90),
        "parts": cases.parts(seed + 2),
    }
    total = 0
    for name, script in suites.items():
        found = differences(script, ours, theirs, fixes_file, work)
        meant = [d for d in found if selector_query(d[0], respelled)]
        found = [d for d in found if d not in meant]
        total += len(found)
        print(f"{name}: {len(script.lines)} commands, {len(found)} differ, {len(meant)} more by design (colour selector)")
        show(found)
    script = suites["searches"]
    found = [d for d in differences(script, ours, theirs, none_file, work) if d[0] not in ("names",)]
    why = collections.Counter(explained(*d, respelled, set(dropped)) for d in found)
    print(f"searches against their catalogue as it is: {len(script.lines)} commands, {len(found)} differ: {dict(why)}")
    unexplained = [d for d in found if explained(*d, respelled, set(dropped)) is None]
    show(unexplained)

    same = generate(rows) == (HERE.parent / "data.blood").read_text(encoding="utf-8")
    print(f"data.blood is what table.py makes of theirs: {same}")
    failed = own.checks(ours, work, run)
    print(f"saved form and per-emoji tones: {len(failed)} failed")
    for line in failed:
        print("    " + line[:400])
    unknown = qualify.check(os.environ["EMOJI_TEST"], rows, ours, work, run) if os.environ.get("EMOJI_TEST") else None
    if unknown is None:
        print("Unicode: not checked, set EMOJI_TEST to its emoji-test.txt")

    blind = 0
    for what, *change in mutants.BREAKS:
        broken = mutants.build(os.environ.get("BLOOD", "blood"), work / "mutants", what.replace(" ", "-"), *change)
        noticed = {n: len(differences(s, broken, theirs, fixes_file, work)) for n, s in suites.items()}
        blind += not any(count > (8 if n == "searches" else 0) for n, count in noticed.items())
        print(f"broken on purpose, {what}: {noticed}")
    return 1 if total or unexplained or failed or unknown or blind or not same else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 1))
