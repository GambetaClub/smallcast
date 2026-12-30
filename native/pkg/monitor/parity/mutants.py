"""Breaks a copy of the package in five ways and shows that each one is caught."""
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import cases
import compare

MUTANTS = [
    ("CPU forgets the nice ticks", "system.blood", " + ticks(p.nice, c.nice)", ""),
    ("a gap of six seconds is averaged across", "system.blood", "MAX_GAP_NS: u64 = 5_000_000_000", "MAX_GAP_NS: u64 = 6_000_000_000"),
    ("the curve is cut more coarsely", "curve.blood", "bend.abs() / 0.6", "bend.abs() / 0.7"),
    ("bridges are counted twice", "system.blood", ', "bridge"]', "]"),
    ("a port query loses the ports that start with it", "processes.blood", "out.push(i) }\n        }\n        return out", "}\n        }\n        return out"),
]


def main():
    work = pathlib.Path(sys.argv[1])
    native = HERE.parents[2]
    rows = cases.everything(1)
    expected = (work / "theirs.out").read_text().split("\n") if (work / "theirs.out").exists() else None
    if expected is None:
        sys.exit("run run.sh 1 with the same --work first")
    expected = compare.Theirs(work).evaluate(rows)
    missed = 0
    for name, file, old, new in MUTANTS:
        copy = work / "mutant"
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(native, copy, symlinks=True)
        source = copy / "pkg/monitor" / file
        text = source.read_text()
        if text.count(old) != 1:
            sys.exit(f"{name}: the text to break is not there once")
        source.write_text(text.replace(old, new))
        got = compare.ours(work, compare.build(work, copy, "broken"), rows)
        wrong = len(compare.differences(expected, got, rows))
        missed += wrong == 0
        print(f"{name}: {wrong} lines differ")
    print("PASS" if not missed else "FAIL")
    sys.exit(1 if missed else 0)


if __name__ == "__main__":
    main()
