import argparse
import collections
import datetime
import hashlib
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zoneinfo

HERE = pathlib.Path(__file__).resolve().parent
PACKAGE = HERE.parent
SWITCHBLADE = "https://github.com/anomalyco/switchblade"
COMMIT = "63addd12b6861b5e75c6711b297fe5cae9e29952"
RELEASES = "https://github.com/anomalyco/blood/releases/download/v0.0.28/"
UTC = datetime.timezone.utc
ANCHOR = int(datetime.datetime(2027, 3, 15, 10, tzinfo=UTC).timestamp())


def run(args, **kw):
    done = subprocess.run([str(a) for a in args], capture_output=True, text=True, **kw)
    if done.returncode:
        sys.exit(f"{args[0]} failed\n{done.stdout[-4000:]}\n{done.stderr[-4000:]}")
    return done


def fetch_switchblade(work):
    source = work / "switchblade"
    if not source.exists():
        run(["git", "clone", "--quiet", SWITCHBLADE, source])
    run(["git", "-C", source, "checkout", "--quiet", COMMIT])
    if run(["git", "-C", source, "rev-parse", "HEAD"]).stdout.strip() != COMMIT:
        sys.exit("Switchblade is not at the pinned commit")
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
    def __init__(self, work):
        self.work = work
        self.blood = fetch_blood28(work)
        self.tree = work / "theirs"
        shutil.rmtree(self.tree / "src", ignore_errors=True)
        shutil.copytree(fetch_switchblade(work), self.tree, dirs_exist_ok=True, symlinks=True)
        # Its windows and GPU libraries are not on a test machine, and no call here reaches them.
        libs = self.tree / "libs/ui/.build/linux"
        libs.mkdir(parents=True, exist_ok=True)
        stub = work / "stub.c"
        stub.write_text("".join(f"void {n}(void){{__builtin_trap();}}\n" for n in ["blood_ui_font_metrics", "blood_ui_measure_text"]))
        run(["clang", "-c", stub, "-o", work / "stub.o"])
        for name in "gui2linux wgpu_native cairo png16 harfbuzz fontconfig freetype wayland-client xkbcommon xcb".split():
            (libs / f"lib{name}.a").unlink(missing_ok=True)
            run(["ar", "rcs", libs / f"lib{name}.a"] + ([work / "stub.o"] if name == "gui2linux" else []))
        (work / "home28").mkdir(exist_ok=True)

    def test(self, script, rounds, name, release=False):
        text = (HERE / "theirs.blood.in").read_text()
        text = text.replace("@SCRIPT@", str(script)).replace("@OUTPUT@", str(self.work / "theirs.out")).replace("@ROUNDS@", str(rounds))
        (self.tree / "src/zz_parity_tests.blood").write_text(text)
        flags = ["--release"] if release else []
        done = run([self.blood, "test", "switchblade", "-k", name, "--show-output"] + flags, cwd=self.tree, env={**os.environ, "HOME": str(self.work / "home28")})
        if "passed=1" not in done.stdout + done.stderr:
            sys.exit(f"Switchblade's driver did not run\n{done.stdout[-4000:]}")
        return done.stdout + done.stderr


def build_ours(work, package, out):
    blood = os.environ.get("BLOOD", "blood")
    run([blood, "build", "timers.parity.main", "--release", "-o", out], cwd=package)
    return out


def stamp(text):
    day, clock = text.split()
    return int(datetime.datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=UTC).timestamp())


def cases():
    lines, wanted = ["session\tcases"], []
    for row in (HERE / "cases.tsv").read_text().split("\n"):
        if not row:
            continue
        mode, text, kind, *rest = row.split("\t")
        lines.append("\t".join(["read" if mode == "root" else "view", str(ANCHOR), "0", text]))
        if kind == "no":
            wanted.append("entry none")
            continue
        value, label = rest
        if kind == "countdown":
            wanted.append(f"entry countdown|{value}|0|{label}")
        elif kind == "stopwatch":
            wanted.append(f"entry stopwatch|0|0|{label}")
        else:
            ends = ANCHOR + int(value[1:]) if value.startswith("+") else stamp(value)
            wanted.append(f"entry {kind}|{ends - ANCHOR}|{ends}|{label}")
    return lines, wanted


def lifecycle():
    lines = []
    for row in (HERE / "lifecycle.txt").read_text().split("\n"):
        if row.startswith("session "):
            lines.append("session\t" + row[8:])
        elif row:
            at, op, *rest = row.split(" ", 2)
            args = rest[0] if rest else ""
            if op in ("root", "reload"):
                fields = [args]
            elif op == "enter":
                first, _, text = args.partition(" ")
                fields = [first, text]
            else:
                fields = args.split(" ") if args else []
            lines.append("\t".join([op, str(ANCHOR + int(at)), "0"] + fields))
    return lines


def sessions_of(output):
    found = {}
    for line in output.split("\n"):
        if line.startswith("session "):
            current = found.setdefault(line[8:], [])
        elif line:
            current.append(line)
    return found


def classify(theirs, ours):
    step = ""
    for a, b in zip(theirs, ours):
        if a.startswith("@ "):
            step = a[2:]
        if a != b:
            if step in ("toggle", "enter") and a.startswith("item ") and "|paused|" in a and "|running|" in b:
                return "paused after its moment had come: theirs pauses it at 00:00, ours lets it finish", step, a, b
            if step == "enter" and a.startswith("said Paused "):
                return "paused after its moment had come: theirs pauses it at 00:00, ours lets it finish", step, a, b
            return "UNEXPLAINED", step, a, b
    return ("UNEXPLAINED", step, f"{len(theirs)} lines", f"{len(ours)} lines") if len(theirs) != len(ours) else None


def compare(work, ours, theirs, sessions, seed):
    case_lines, wanted = cases()
    generated = run(["python3", "-I", HERE / "generate.py", sessions, seed]).stdout.rstrip("\n").split("\n")
    script = work / "script.txt"
    script.write_text("\n".join(case_lines + lifecycle() + generated) + "\n")
    mine = run([ours, "run", script]).stdout
    theirs.test(script, 1, "parity sessions")
    other = (work / "theirs.out").read_text()
    a, b = sessions_of(other), sessions_of(mine)
    failures = []
    for name, output in (("theirs", a), ("ours", b)):
        got = [line for line in output.get("cases", []) if line.startswith("entry ")]
        wrong = sum(x != y for x, y in zip(got, wanted)) + abs(len(got) - len(wanted))
        print(f"cases from their tests: {len(wanted) - wrong}/{len(wanted)} as their tests expect ({name})")
        if wrong:
            failures.append(f"{name} does not give the expected case results")
    kinds = collections.defaultdict(list)
    for name in a:
        found = classify(a[name], b.get(name, []))
        if found:
            kinds[found[0]].append((name, found))
    steps = sum(line.startswith("@ ") for line in other.split("\n"))
    print(f"compared {len(a)} sessions, {steps} steps, {other.count(chr(10))} lines of results; {sum(map(len, kinds.values()))} sessions differ")
    for why, found in kinds.items():
        name, (_, step, x, y) = found[0]
        print(f"  {len(found)} sessions: {why}\n    first: session {name}, step {step}\n      theirs: {x}\n      ours:   {y}")
    if kinds.get("UNEXPLAINED"):
        failures.append("unexplained differences")
    awake = run([ours, "wake", script]).stdout.strip().split("\n")[-1]
    print(awake)
    if "changed_before_waking=0 " not in awake:
        failures.append("the screen changed while the app would have slept")
    return failures


def transitions(name, start, end):
    zone = zoneinfo.ZoneInfo(name)

    def offset(t):
        return int(datetime.datetime.fromtimestamp(t, zone).utcoffset().total_seconds())

    found, at, last = [], start, offset(start)
    while at < end:
        after = min(at + 86400, end)
        if offset(after) != last:
            low, high = at, after
            while high - low > 1:
                middle = (low + high) // 2
                low, high = (middle, high) if offset(middle) == last else (low, middle)
            last = offset(high)
            found.append((high, last))
            at = high
        else:
            at = after
    return offset(start), found


def spec_of(first, changes):
    return ";".join([str(first)] + [f"{at}={off}" for at, off in changes])


def instants(zone, local):
    naive = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=local)
    stamps = [int(naive.replace(tzinfo=zone, fold=fold).timestamp()) for fold in (0, 1)]
    valid = sorted({t for t in stamps if datetime.datetime.fromtimestamp(t, zone).replace(tzinfo=None) == naive})
    return valid if valid else [stamps[0]]


def next_alarm(zone, now, minute, day=None):
    today = (datetime.datetime.fromtimestamp(now, zone).date() - datetime.date(1970, 1, 1)).days
    for d in [day] if day is not None else [today, today + 1, today + 2]:
        for t in instants(zone, d * 86400 + minute * 60):
            if t > now:
                return t
    return None


def zone_check(work, ours, theirs):
    start = int(datetime.datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    end = int(datetime.datetime(2030, 1, 1, tzinfo=UTC).timestamp())
    names = sorted(zoneinfo.available_timezones() - {"localtime", "Factory"})
    lines, wanted, alarms, expected = [], [], ["session\tzones"], []
    seen = set()
    for name in names:
        zone = zoneinfo.ZoneInfo(name)
        first, changes = transitions(name, start, end)
        spec = spec_of(first, changes)
        lines.append(f"zone\t{spec}\t{start}\t{end}")
        wanted.append("between same")
        before = first
        locals_ = [start + 86400 * 40 + first]
        for at, after in changes:
            for base in (at + before, at + after):
                locals_ += [base + d for d in (-3600, -61, -1, 0, 1, 1800, 3599, 3600, 3601)]
            before = after
        for local in locals_:
            found = instants(zone, local)
            lines.append(f"at\t{local}")
            wanted.append(f"{found[0]} {found[1] if len(found) > 1 else '-'}")
        if spec in seen:
            continue
        seen.add(spec)
        before = first
        for at, after in changes[:4]:
            gap_or_repeat = (at + min(before, after)) // 60 % 1440
            for now in (at - 7200, at - 90000, at + 60):
                for minute in sorted({(gap_or_repeat + d) % 1440 for d in (-60, 0, 30, 90, 240)} | {420}):
                    words = f"{minute // 60}:{minute % 60:02d}"
                    today = (datetime.datetime.fromtimestamp(now, zone).date() - datetime.date(1970, 1, 1)).days
                    later = datetime.date(1970, 1, 1) + datetime.timedelta(days=today + 3)
                    for text, day in ((f"alarm {words}", None), (f"alarm tomorrow {words}", today + 1), (f"alarm {later.isoformat()} {words}", today + 3)):
                        alarms.append("\t".join(["read", str(now), spec, text]))
                        expected.append(next_alarm(zone, now, minute, day))
            before = after
    zones, script = work / "zones.txt", work / "alarms.txt"
    zones.write_text("\n".join(lines) + "\n")
    script.write_text("\n".join(alarms) + "\n")
    got = run([ours, "zones", zones]).stdout.rstrip("\n").split("\n")
    wrong = sum(x != y for x, y in zip(got, wanted)) + abs(len(got) - len(wanted))
    print(f"zone database: {len(names)} zones 2026-2029, {len(wanted)} conversions, {wrong} wrong")

    def answers(output):
        return [None if line == "entry none" else int(line.split("|")[2]) for line in output.split("\n") if line.startswith("entry ")]

    mine = answers(run([ours, "run", script]).stdout)
    missed = sum(x != y for x, y in zip(mine, expected)) + abs(len(mine) - len(expected))
    print(f"alarms around a change of offset: {len(expected)} typed, ours wrong {missed}", end="")
    failures = [f"{wrong} zone conversions"] if wrong else []
    if missed:
        failures.append(f"{missed} alarm times")
    if theirs:
        theirs.test(script, 1, "parity sessions")
        other = answers((work / "theirs.out").read_text())
        off = collections.Counter("refused or set when it should not be" if x is None or y is None else f"{(x - y) / 3600:+g} h" for x, y in zip(other, expected) if x != y)
        print(f", theirs wrong {sum(off.values())}: {dict(off.most_common(6))}")
    else:
        print()
    return failures


def clock_traps(work, ours, theirs):
    def at(wall, steady):
        return f"{ANCHOR + wall}/{ANCHOR + steady}"

    plays = {
        "set back an hour": [(0, 0), (-3540, 60), (-3000, 600), (1800, 5400)],
        "set forward an hour": [(0, 0), (3660, 60), (4200, 600)],
        "slept past both": [(0, 0), (7200, 7200)],
    }
    lines = []
    for name, moments in plays.items():
        lines += [f"session\t{name}", f"root\t{at(0, 0)}\t0\ttimer 10m countdown", f"root\t{at(0, 0)}\t0\talarm 10:30 clock"]
        lines += [f"tick\t{at(*m)}\t0" for m in moments[1:]]
    script = work / "clock.txt"
    script.write_text("\n".join(lines) + "\n")
    mine = sessions_of(run([ours, "run", script]).stdout)
    theirs.test(script, 1, "parity sessions")
    other = sessions_of((work / "theirs.out").read_text())
    for name, moments in plays.items():
        print(f"clock {name}:")
        for side, output in (("theirs", other), ("ours", mine)):
            step, fired = 0, []
            for line in output[name]:
                if line == "@ tick":
                    step += 1
                elif line.startswith("due "):
                    wall, steady = moments[step]
                    fired.append(f"{line.split('|')[1]} at clock {wall:+d} s, {steady} s elapsed")
            print(f"  {side}: {'; '.join(fired) or 'nothing fired'}")
    return []


def saved_traps(work, ours):
    later = (ANCHOR + 10**9) * 1000
    files = {
        "a newer version": '{"version":7,"theme":"x","timers":[{"id":1,"kind":"interval","state":"running","label":"a","ends_ms":%d,"total_ms":60000,"sound":"bell"}]}' % (ANCHOR * 1000 + 60000),
        "a countdown written by a clock far ahead": '{"version":1,"saved_ms":%d,"timers":[{"id":1,"kind":"countdown","state":"running","label":"b","total_ms":60000,"ends_ms":%d}]}' % (later, later + 60000),
        "wrong types and huge numbers": '{"next_id":"x","timers":[{"id":-4,"state":7,"ends_ms":1e308,"total_ms":"9"},5,{"state":"running","ends_ms":99999999999999999999}]}',
        "not JSON": "{",
    }
    lines = []
    for name, text in files.items():
        lines += [f"session\t{name}", f"load\t{ANCHOR}\t0\t{text}"]
    script = work / "saved.txt"
    script.write_text("\n".join(lines) + "\n")
    for name, output in sessions_of(run([ours, "run", script]).stdout).items():
        print(f"saved file, {name}: " + next(line for line in output if line.startswith(("saved ", "unreadable"))))
    return []


def measure(work, ours, theirs, script):
    text = theirs.test(script, 200, "parity measure", release=True)
    print("hour with countdowns of 10, 25 and 90 minutes, logic only, nothing drawn")
    for line in text.split("\n"):
        if line.startswith("MEASURE "):
            print("  theirs " + line[8:])
    for shown in (0, 1):
        print(f"  ours   shown={bool(shown)} " + run([ours, "measure", shown, 200]).stdout.strip())


MUTATIONS = [
    ("a bare number after a comma reads as minutes", "read.blood", "previous == 3600 && !after_comma &&", "previous == 3600 &&"),
    ("resume starts the whole length again", "model.blood", "whole_second_up(now.wall_ms + t.items[i].left_ms)", "whole_second_up(now.wall_ms + t.items[i].total_ms)"),
    ("a day without a time means 8:00", "when.blood", "DEFAULT_MINUTE: i64 = 540", "DEFAULT_MINUTE: i64 = 480"),
    ("due one second late", "due.blood", "if ends > now.wall_ms { continue }", "if ends >= now.wall_ms { continue }"),
    ("a skipped local time lands before the gap", "clock.blood", "if !a_holds && b_holds { (b, .None) } else { (a, .None) }", "if !a_holds { (b, .None) } else { (a, .None) }"),
]


def mutate(work, theirs):
    survived = []
    for why, name, old, new in MUTATIONS:
        root = work / "mutant"
        shutil.rmtree(root, ignore_errors=True)
        shutil.copytree(PACKAGE, root / "timers", ignore=shutil.ignore_patterns("__pycache__"))
        (root / "workspace.blood").write_text('Workspace {\n    members: ["timers"]\n    toolchain: "0.0.19"\n}\n')
        source = root / "timers" / name
        text = source.read_text()
        if text.count(old) != 1:
            sys.exit(f"mutation no longer applies: {why}")
        source.write_text(text.replace(old, new))
        ours = build_ours(work, root / "timers", work / "mutant-bin")
        print(f"\n--- broken on purpose: {why}")
        failures = compare(work, ours, theirs, 500, 7) + zone_check(work, ours, None)
        print("caught: " + "; ".join(failures) if failures else "NOT CAUGHT")
        if not failures:
            survived.append(why)
    return survived


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--sessions", type=int, default=4000)
    args.add_argument("--seed", type=int, default=7)
    args.add_argument("--mutate", action="store_true")
    args.add_argument("--measure", action="store_true")
    opts = args.parse_args()
    if platform.system() != "Linux":
        sys.exit("this comparison builds Switchblade's tests with stand-in libraries, on Linux only")
    work = pathlib.Path(os.environ.get("TIMERS_WORK") or pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / "smallcast-timers-parity").resolve()
    work.mkdir(parents=True, exist_ok=True)
    theirs = Theirs(work)
    ours = build_ours(work, PACKAGE, work / "ours")
    if opts.mutate:
        failures = mutate(work, theirs)
    else:
        failures = compare(work, ours, theirs, opts.sessions, opts.seed)
        failures += zone_check(work, ours, theirs)
        failures += clock_traps(work, ours, theirs)
        failures += saved_traps(work, ours)
        if opts.measure:
            (work / "empty.txt").write_text("session\tnone\n")
            measure(work, ours, theirs, work / "empty.txt")
    if failures:
        sys.exit("FAILED: " + "; ".join(failures))
    print("ok")


main()
