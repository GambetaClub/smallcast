import argparse
import hashlib
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import cases

SWITCHBLADE = "https://github.com/anomalyco/switchblade"
COMMIT = "63addd12b6861b5e75c6711b297fe5cae9e29952"
RELEASES = "https://github.com/anomalyco/blood/releases/download/v0.0.28/"


def run(args, **kw):
    done = subprocess.run([str(a) for a in args], capture_output=True, text=True, **kw)
    if done.returncode:
        sys.exit(f"{args[0]} failed\n{done.stdout[-6000:]}\n{done.stderr[-6000:]}")
    return done


def fetch_switchblade(work):
    source = work / "switchblade"
    if not source.exists():
        run(["git", "clone", "--quiet", SWITCHBLADE, source])
    run(["git", "-C", source, "checkout", "--quiet", COMMIT])
    return source


def fetch_blood28(work):
    if os.environ.get("BLOOD28"):
        return pathlib.Path(os.environ["BLOOD28"])
    arch = {"x86_64": "x86_64", "aarch64": "arm64"}[platform.machine()]
    name = f"blood-0.0.28-linux-{arch}.tar.gz"
    folder = work / "blood28"
    if not (folder / "blood").exists():
        folder.mkdir(exist_ok=True)
        sums = urllib.request.urlopen(RELEASES + "SHA256SUMS.txt").read().decode()
        data = urllib.request.urlopen(RELEASES + name).read()
        wanted = next(line.split()[0] for line in sums.splitlines() if line.endswith(name))
        if hashlib.sha256(data).hexdigest() != wanted:
            sys.exit("the Blood 0.0.28 download does not match SHA256SUMS.txt")
        (work / name).write_bytes(data)
        with tarfile.open(work / name) as packed:
            packed.extractall(folder, filter="data")
    return folder / "blood"


class Theirs:
    """Switchblade at the pinned commit, with one test added that calls its own functions."""

    def __init__(self, work):
        self.work = work
        self.blood = fetch_blood28(work)
        self.tree = work / "theirs"
        shutil.copytree(fetch_switchblade(work), self.tree, dirs_exist_ok=True, symlinks=True)
        # Its windows and GPU libraries are not needed, and no call here reaches them.
        libs = self.tree / "libs/ui/.build/linux"
        libs.mkdir(parents=True, exist_ok=True)
        stub = work / "stub.c"
        stub.write_text("".join(f"void {n}(void){{__builtin_trap();}}\n" for n in ["blood_ui_font_metrics", "blood_ui_measure_text"]))
        run(["clang", "-c", stub, "-o", work / "stub.o"])
        for name in "gui2linux wgpu_native cairo png16 harfbuzz fontconfig freetype wayland-client xkbcommon xcb".split():
            (libs / f"lib{name}.a").unlink(missing_ok=True)
            run(["ar", "rcs", libs / f"lib{name}.a"] + ([work / "stub.o"] if name == "gui2linux" else []))
        (work / "home28").mkdir(exist_ok=True)

    def evaluate(self, rows):
        given, got = self.work / "cases.tsv", self.work / "theirs.out"
        given.write_text("\n".join(rows) + "\n")
        text = (HERE / "theirs.blood.in").read_text().replace("@CASES@", str(given)).replace("@OUTPUT@", str(got))
        (self.tree / "src/zz_parity_tests.blood").write_text(text)
        done = run([self.blood, "test", "switchblade", "-k", "parity evaluate", "--show-output"],
                   cwd=self.tree, env={**os.environ, "HOME": str(self.work / "home28")})
        if "passed=1" not in done.stdout + done.stderr:
            sys.exit(f"Switchblade's side did not run\n{done.stdout[-6000:]}")
        return got.read_text().split("\n")


def build(work, native, name="ours"):
    out = work / name
    run([os.environ.get("BLOOD", "blood"), "build", "monitor.parity.main", "--release", "-o", out], cwd=native / "pkg/monitor")
    return out


def ours(work, binary, rows):
    given, got = work / "cases.tsv", work / "ours.out"
    given.write_text("\n".join(rows) + "\n")
    done = subprocess.run([str(binary), "eval", str(given), str(got)], capture_output=True, text=True)
    return got.read_text().split("\n") if done.returncode == 0 else [f"crashed {done.returncode}"]


def differences(expected, actual, rows):
    out = [i for i, (a, b) in enumerate(zip(expected, actual)) if a != b]
    if len(expected) != len(actual):
        out.append(min(len(expected), len(actual)))
    return out


def shares(rng):
    """The CPU shares of the process list, against the formula of sys_mac.m."""
    rows, wanted = [], []
    for _ in range(400):
        own, processes = cases.process_list(rng, rng.randrange(1, 12))
        processes = [p for p in processes if p[0] > 1 and p[0] != own]
        dt = rng.choice([10_000_000, 50_000_000, 10**9, 3 * 10**9, rng.randrange(10**8, 10**10)])
        used = {cpu: rng.choice([0, rng.randrange(0, 10 * dt), 200 * dt]) for _, cpu, *_ in processes}
        before = cases.listing(10**9, own, processes, lambda cpu: 0)
        now = cases.listing(10**9 + dt, own, processes, lambda cpu: used[cpu])
        rows.append(f"list\t{before}\t{now}\t\t0\t\t{own}")
        share = {pid: (0 if dt < 50_000_000 else min(used[cpu] * 1000 // dt, 9999), mem, pid) for pid, cpu, mem, *_ in processes}
        order = sorted(share.values(), key=lambda s: (-s[0], -s[1], s[2]))
        wanted.append(f"rows {len(order)}: " + " ".join(str(s[2]) for s in order) if order else "rows 0:")
    return rows, wanted


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("seed", nargs="?", type=int, default=1)
    parser.add_argument("--work", default=os.path.join(tempfile.gettempdir(), "monitor-parity"))
    args = parser.parse_args()
    work = pathlib.Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    native = HERE.parents[2]

    rows = cases.everything(args.seed)
    switchblade = Theirs(work)
    theirs = switchblade.evaluate(rows)
    mine = ours(work, build(work, native), rows)
    wrong = differences(theirs, mine, rows)
    kinds = {}
    for row in rows:
        kinds[row.split("\t")[0]] = kinds.get(row.split("\t")[0], 0) + 1
    print("cases:", ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())))
    print(f"lines compared: {len(theirs)}, different: {len(wrong)}")
    for i in wrong[:8]:
        print(f"  line {i}\n    theirs {theirs[i][:400]}\n    ours   {mine[i][:400] if i < len(mine) else ''}")

    import random
    share_rows, wanted = shares(random.Random(args.seed))
    got = [line for line in ours(work, work / "ours", share_rows) if line.startswith("rows ")]
    bad = sum(a != b for a, b in zip(wanted, got)) + abs(len(wanted) - len(got))
    print(f"process CPU shares: {len(wanted)} lists, different: {bad}")
    on_purpose = cases.known()
    for name, a, b in zip(["ticks wrap", "ticks wrap", "reset at the wrap", "reset at the wrap"],
                          switchblade.evaluate(on_purpose), ours(work, work / "ours", on_purpose)):
        print(f"known, {name}: theirs {a.split(chr(92))[0]!r}, ours {b.split(chr(92))[0]!r}")
    keys = subprocess.run([str(work / "ours"), "keys"], capture_output=True, text=True).stderr
    failed = "KEYS failed=0" not in keys
    print(f"keys, clicks and the order of the reads: {keys.count(chr(10)) - 1} checks, {'some failed' if failed else 'all as expected'}")
    if failed:
        print(keys)
    print("PASS" if not wrong and not bad and not failed else "FAIL")
    sys.exit(1 if wrong or bad or failed else 0)


if __name__ == "__main__":
    main()
