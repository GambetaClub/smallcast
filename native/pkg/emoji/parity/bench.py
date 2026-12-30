"""One search for every letter typed, ours and Switchblade's in turn: python3 bench.py OURS THEIRS FIXES WORK"""
import pathlib
import subprocess
import sys

sys.dont_write_bytecode = True

from cases import NOW, Script

WORDS = ["thumbs up", "fire", "rocket", "heart", "smile", "party", "lgtm", "coffee", "green heart", "rokcet", "thmb",
         "flag of spain", ":tada:", "asdfgh", "cat"]
PICKS = ["👍", "🔥", "🚀", "❤️", "😂", "🎉", "☕", "💚", "🐱", "✅", "👀", "🙏", "✨", "🤔", "😭", "💯", "🥳", "🤝", "👋", "🍕"]
RUNS, REPEATS = 10, 3


def history(script, used):
    if used:
        for i in range(400):
            script.add("record", PICKS[i % len(PICKS)], WORDS[i % len(WORDS)][:2 + i % 4], NOW - 4000 + i)
        for glyph in PICKS[:6]:
            script.add("fav_add", glyph)


def script_of(used):
    script = Script()
    script.add("reset")
    history(script, used)
    queries = [word[:n] for word in WORDS for n in range(1, len(word) + 1)]
    for _ in range(REPEATS + 1):
        for query in queries:
            script.add("bench", "search", query, NOW)
        script.add("bench", "grid", "", NOW)
    return script, queries


def measure(command, lines):
    done = subprocess.run(command, capture_output=True, check=True)
    out = done.stdout.decode().split("\n")
    return [tuple(map(int, out[i].split())) for i, line in enumerate(lines) if line.startswith("bench")]


def middle(values):
    return sorted(values)[len(values) // 2]


def slow(values):
    return sorted(values)[int(len(values) * 0.95)]


def main(ours, theirs, fixes, work):
    work = pathlib.Path(work)
    for used in (False, True):
        script, queries = script_of(used)
        path = work / "bench.txt"
        path.write_text(script.text(), encoding="utf-8")
        results = {"ours": [], "theirs": []}
        for run in range(RUNS):
            sides = [("ours", [ours, str(path)]), ("theirs", [theirs, str(path), fixes])]
            for name, command in sides if run % 2 == 0 else sides[::-1]:
                rows = measure(command, script.lines)
                results[name] += rows[len(queries) + 1:]
        print(f"\n{'20 emoji used, 6 favorites' if used else 'nothing used yet'}: {len(queries)} keystrokes, {RUNS} runs of {REPEATS}")
        print(f"{'':26}{'ours middle':>13}{'theirs':>10}{'ours 95th':>12}{'theirs':>10}{'ours allocs':>13}{'theirs':>9}{'ratio':>8}")
        groups = [("all letters", lambda q: q != ""), ("1 letter", lambda q: len(q) == 1), ("2 letters", lambda q: len(q) == 2),
                  ("3 or more", lambda q: len(q) >= 3), ("finds by guessing", lambda q: q in ("rokc", "rokce", "rokcet", "thm", "thmb")),
                  ("finds nothing", lambda q: q in ("asdf", "asdfg", "asdfgh")), ("opening, empty query", lambda q: q == "")]
        every = queries + [""]
        for label, wanted in groups:
            picked = {n: [r for i, r in enumerate(rows) if wanted(every[i % len(every)])] for n, rows in results.items()}
            a, b = ([r[0] / 1000 for r in picked[n]] for n in ("ours", "theirs"))
            x, y = (middle([r[1] for r in picked[n]]) for n in ("ours", "theirs"))
            print(f"{label:26}{middle(a):>10.1f} us{middle(b):>7.1f} us{slow(a):>9.1f} us{slow(b):>7.1f} us{x:>13}{y:>9}{middle(b) / middle(a):>7.1f}x")
        counts = {n: [r[2] for r in rows] for n, rows in results.items()}
        print("same number of results on both sides:", counts["ours"] == counts["theirs"])


if __name__ == "__main__":
    main(*sys.argv[1:5])
