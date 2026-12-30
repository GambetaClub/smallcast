"""Times Switchblade's functions and ours in turns."""
import os
import pathlib
import re
import statistics
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import compare

TURNS = 5


def main():
    work = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.gettempdir() + "/monitor-parity")
    work.mkdir(parents=True, exist_ok=True)
    theirs = compare.Theirs(work)
    (theirs.tree / "src/zz_parity_tests.blood").write_text((HERE / "bench_theirs.blood.in").read_text())
    ours = compare.build(work, HERE.parents[2])
    found = {"theirs": {}, "ours": {}}
    notes = {}
    for _ in range(TURNS):
        a = compare.run([theirs.blood, "test", "switchblade", "-k", "parity bench", "--release", "--show-output"],
                        cwd=theirs.tree, env={**os.environ, "HOME": str(work / "home28")})
        b = compare.run([ours, "bench"])
        for side, done in (("theirs", a), ("ours", b)):
            text = done.stdout + done.stderr
            for name, median, high, allocations in re.findall(r"BENCH (\w+) (\d+) (\d+) (\d+)", text):
                found[side].setdefault(name, []).append((int(median), int(high), int(allocations)))
            notes[side] = sorted(set(re.findall(r"(?:FRAME|FOUND) .*", text)))
    print(f"{TURNS} turns of 40 batches; ns each: middle value, slowest 5%, allocations")
    for name in found["ours"]:
        row = {}
        for side in found:
            values = found[side][name]
            row[side] = [statistics.median(v[i] for v in values) for i in range(3)]
        ratio = row["theirs"][0] / max(row["ours"][0], 1)
        print(f"{name:8} theirs {row['theirs'][0]:>9} {row['theirs'][1]:>9} {row['theirs'][2]:>5}   ours {row['ours'][0]:>9} {row['ours'][1]:>9} {row['ours'][2]:>5}   theirs/ours {ratio:.2f}")
    for side in notes:
        print(side, "; ".join(notes[side]))


if __name__ == "__main__":
    main()
