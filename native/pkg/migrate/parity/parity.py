import contextlib
import json
import multiprocessing
import os
import random
import re
import resource
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit(f"parity.py needs Python 3.10 or newer, not {sys.version.split()[0]}")

SEEDS = int(sys.argv[4]) if len(sys.argv) > 4 else 200
KILLS = int(sys.argv[5]) if len(sys.argv) > 5 else 240
JOBS = 6
WORK = Path(tempfile.mkdtemp(prefix="migrate-"))
WORK.chmod(0o755)
MIGRATE, BLOOD, RUST = (shutil.copy(p, WORK / n) for p, n in zip(sys.argv[1:4], ["migrate", "store", "rust"]))
ROOT = os.getuid() == 0
OLD = "2026-01-01T00:00:00Z"
WEB = "Library/WebKit/com.smallcast.app/WebsiteData/Default/salt/origin/LocalStorage/localstorage.sqlite3"
LISTS = ["snippets.json", "quicklinks.json"]
DATA = ["config.json", "workspaces", "clipboard.json", "analytics.jsonl", "recommender_state.json", "recents.json", "zoom.json"]
TOP = ["clipboard.json", "analytics.jsonl", "recommender_state.json"]
# Decided in docs/adr/0003: the settings of the commands that are gone. The Rust version always writes them, ours only keeps what a file has.
GONE = ("show_vite_inline", "show_docker_inline", "github_repos")
JUNK = {
    "instance.lock": "", "apps_cache.json": "[]", "icons/a.png": "png", ".backup-git/HEAD": "ref", ".gitignore": "*.tmp",
    "config.json.tmp": '{"act', "clipboard.json.tmp": "[", "workspaces/w1/snippets.json.tmp": '[{"id', ".DS_Store": "x",
}
EXTRAS = {
    "themes/mine.json": '{"id": "mine"}', "config.json.corrupt": "{", "note.txt": "keep",
    "workspaces/w1/todo.md": "- a", "workspaces/stray.json": "{}",
}

# Holds a write transaction open on a database whose rows are only in its log.
WEB_WRITER = """
import json, sqlite3, sys
path, values, table = sys.argv[1], json.loads(sys.argv[2]), "CREATE TABLE ItemTable (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB NOT NULL ON CONFLICT FAIL)"
db = sqlite3.connect(path, isolation_level=None)
db.execute("PRAGMA journal_mode=WAL")
db.execute("PRAGMA wal_autocheckpoint=0")
db.execute(table)
db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
put = lambda k, v: db.execute("INSERT INTO ItemTable VALUES (?, ?)", (k, v.encode("utf-16-le")))
put("smallcast.entries", "x" * 9000)
put("ui-zoom", "9")
for k, v in values.items():
    put(k, v)
db.execute("BEGIN IMMEDIATE")
put("ui-zoom", "7")
print("ready", flush=True)
sys.stdin.read()
db.execute("ROLLBACK")
put("after", "1")
print(db.execute("PRAGMA integrity_check").fetchone()[0], flush=True)
"""


class Mismatch(Exception):
    pass


def check(ok, what):
    if not ok:
        raise Mismatch(what)


def ops(program, root, script, home=None, timeout=60):
    """Runs the ops on `root`, whatever its name is."""
    with tempfile.TemporaryDirectory(dir=WORK) as base:
        base = Path(base)
        (base / "ops.json").write_text(json.dumps(script))
        (base / "smallcast").symlink_to(root)
        argv = [BLOOD, root, home or base, base / "ops.json"] if program == BLOOD else [RUST, base / "ops.json"]
        if sys.platform == "darwin":
            (base / "Library").mkdir()
            (base / "Library/Application Support").symlink_to(base)
        env = {"HOME": str(base), "XDG_DATA_HOME": str(base)}
        done = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=timeout)
        check(done.returncode == 0, f"{Path(program).name}: {done.stderr}")
        return [json.loads(line, parse_float=str) for line in done.stdout.split("\n") if line]


def command(home, new="smallcast-blood"):
    support = home / "Library/Application Support"
    return [MIGRATE, support / "smallcast", support / new, home]


def migrate(home, new="smallcast-blood", **options):
    done = subprocess.run(command(home, new), capture_output=True, text=True, timeout=60, **options)
    check(done.returncode == 0, f"exit {done.returncode}: {done.stderr}")
    return json.loads(done.stdout)


def state(root):
    """Everything about a folder but its access times."""
    out = {}
    for p in [root, *sorted(root.rglob("*"))]:
        s = p.lstat()
        body = os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() and s.st_mode & 0o400 else None
        out[str(p)] = (body, s.st_mode, s.st_mtime_ns, s.st_ctime_ns, s.st_ino, s.st_size)
    return out


WORDS = ["alpha", "déjà", "日本", "😀", '"', "\\", "\n", "\t", "\0", "\u2028", " ", "{x}", "null", "0"]


def words(r, most=5):
    return "".join(r.choice(WORDS) for _ in range(r.randint(0, most)))


def some(r, value):
    return value if r.random() < 0.6 else {}


def unknown(r):
    return some(r, {"future": [1.5, {"b": 12345678901234567890123}], "zz": None})


def item(r, n, body):
    out = {"id": f"old-{n}", "name": words(r), body: words(r), "created_at": OLD, "updated_at": OLD}
    out |= some(r, {"deleted": r.random() < 0.4}) | some(r, {"rev": r.choice([0, 7, 2**53 + 1])}) | unknown(r)
    return out | some(r, {"keyword": r.choice([None, "kw"])})


def dump(r, path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=r.random() < 0.5, indent=r.choice([None, 2])))


def actions(r, n):
    kinds = [
        lambda: {"op": "create_snippet", "name": words(r), "text": words(r, 20), "keyword": "k", "sensitive": r.random() < 0.5},
        lambda: {"op": "create_quicklink", "name": words(r), "url": words(r), "open_in": r.choice(["chrome", "safari"])},
        lambda: {"op": "delete_snippet", "nth": 0},
        lambda: {"op": "clip_record", "text": words(r) + str(r.random())},
        lambda: {"op": "append", "events": [event(r) for _ in range(r.randint(1, 5))]},
    ]
    return [r.choice(kinds)() for _ in range(n)]


def event(r):
    data = {"kind": "App", "name": words(r), "q": words(r), "dwell_ms": r.randint(1, 900), "success": True}
    return {"ts": 1_700_000_000_000 + r.randint(0, 10**9), "session_id": "s", "kind": r.choice(["open", "execute"]), "data": data}


def old_folder(r, home):
    """Written by the original Rust store on top of files with fields it does not know."""
    old = home / "Library/Application Support/smallcast"
    ids = [f"w{n}" for n in range(1, r.randint(2, 4))]
    config = {"active_workspace": "w1", "workspaces": [{"id": i, "name": words(r)} | unknown(r) for i in ids]}
    config |= some(r, {"screenshot_dirs": [words(r)], "github_repos": ["a/b"]}) | {"enable_recommendations": r.random() < 0.5}
    remote = {"enabled": True, "remote": "git@example.com:a/b.git", "branch": "b", "include_analytics": True}
    config["backup"] = remote | some(r, {"last_synced_ms": 5, "last_error": "e", "auto_interval_min": 3})
    for i in [*ids, "deleted"]:
        dump(r, old / "config.json", config | {"active_workspace": i})
        for name, body in zip(LISTS, ["text", "url"]):
            if r.random() < 0.6:
                dump(r, old / "workspaces" / i / name, [item(r, n, body) for n in range(r.randint(0, 3))])
        ops(RUST, old, actions(r, r.randint(1, 5)))
    dump(r, old / "config.json", config)
    if r.random() < 0.5:
        ops(RUST, old, [{"op": "set_config", "enable_recommendations": False}])
    dump(r, old / "recommender_state.json", {"version": 1, "weights": [0.5, -1.25], "items": {words(r): {"exec_count": 2}}})
    with open(old / "analytics.jsonl", "a") as f:
        f.write(r.choice(["", '{"kind":"open","ts":5,"data":null}\n', '{"kind":"op']))
    return old


def put(old, files):
    for name, text in files.items():
        (old / name).parent.mkdir(parents=True, exist_ok=True)
        (old / name).write_text(text)


class Web:
    def __init__(self, home, values, path=WEB):
        self.path = home / path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        argv = [sys.executable, "-c", WEB_WRITER, self.path, json.dumps(values)]
        self.writer = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        check(self.writer.stdout.readline() == "ready\n", "no database")
        check(Path(f"{self.path}-wal").stat().st_size > 0, "nothing in the log")

    def close(self):
        check(self.writer.communicate("")[0] == "ok\n", "the open writer was disturbed")


def recents(r):
    return {f"App:{n}{words(r)}": 1_700_000_000_000 + r.randint(0, 10**6) for n in range(r.randint(0, 24))}


def readings(program, root, ids):
    """What a program reads from a folder, asked of a copy because reading can write."""
    out = {}
    with tempfile.TemporaryDirectory(dir=WORK) as base:
        copy = Path(base) / "root"
        shutil.copytree(root, copy)
        config = json.loads((copy / "config.json").read_text())
        script = [{"op": "config"}, {"op": "items"}, {"op": "clip_entries"}, {"op": "recent", "limit": 10**6}, {"op": "summary"}]
        out["top"] = ops(program, copy, script)
        for i in ids:
            (copy / "config.json").write_text(json.dumps(config | {"active_workspace": i}))
            out[i] = ops(program, copy, [{"op": "items"}])
    return out


def known(value):
    if isinstance(value, dict):
        return {k: known(v) for k, v in value.items() if k not in ["future", "zz"]}
    return [known(v) for v in value] if isinstance(value, list) else value


def switched_off(config):
    return config | {"backup": config["backup"] | {"enabled": False, "last_synced_ms": None, "last_error": None}}


def private(new):
    for p in new.rglob("*"):
        want = 0o700 if p.is_dir() else 0o600
        check(p.stat().st_mode & 0o777 == want and not p.is_symlink(), f"{p} has mode {p.stat().st_mode & 0o777:o}")


def covers(got, want):
    if isinstance(want, dict):
        return all(k in got and covers(got[k], v) for k, v in want.items())
    return got == want


def whole(old, new, missing=()):
    """The new folder holds all of the old one, byte for byte except the config."""
    names = [n for n in TOP if (old / n).exists()]
    names += [str(p.relative_to(old)) for p in old.glob("workspaces/*/*") if p.name in LISTS and p.exists()]
    for name in set(names) - set(missing):
        check((new / name).exists(), f"{name} is missing")
        check((new / name).read_bytes() == (old / name).read_bytes(), f"{name} differs")
    if "config.json" not in missing:
        want, got = (json.loads((d / "config.json").read_text(), parse_float=str) for d in (old, new))
        check(covers(got, switched_off(want)), f"config\n  want {switched_off(want)}\n  got  {got}")
    check(not list(new.glob("migration.*")) and not (new / "migration/data").exists(), "leftovers")
    check(not list(new.rglob("*.damaged-*")), f"the store's own copy of a damaged file is left: {list(new.rglob('*.damaged-*'))}")
    private(new)


def folder(seed):
    r = random.Random(seed)
    home = WORK / f"seed-{seed}"
    old = old_folder(r, home)
    new = old.with_name("smallcast-blood")
    put(old, JUNK | EXTRAS)
    if r.random() < 0.3:
        real = home / "elsewhere.json"
        dump(r, real, [item(r, 1, "text")])
        (old / "workspaces/w1/snippets.json").unlink(missing_ok=True)
        (old / "workspaces/w1/snippets.json").symlink_to(real)
    if r.random() < 0.5:
        new.mkdir(mode=0o700)
        (new / "lock").touch(0o600)
    used = recents(r)
    values = {"smallcast.recents": json.dumps(used, ensure_ascii=False)} | some(r, {"ui-zoom": "1.2000000000000002"})
    web = Web(home, values)
    dev = Web(home, {"smallcast.recents": '{"App:dev":5}'}, WEB.replace("origin", "dev"))
    before = state(home / "Library/WebKit"), state(old)
    report = migrate(home)
    check((state(home / "Library/WebKit"), state(old)) == before, "the old data changed")
    web.close()
    dev.close()
    check(report["problems"] == [] and sorted(report["extras"]) == sorted(EXTRAS), f"report {report}")
    whole(old, new)
    for name, text in EXTRAS.items():
        check((new / "migration/kept" / name).read_text() == text, f"{name} was not kept")
    want = {n for n in DATA if n not in TOP or (old / n).exists()} | {"migration"}
    check(set(os.listdir(new)) - {"lock"} == want, f"files {os.listdir(new)}")
    got = json.loads((new / "recents.json").read_text())
    if used:
        check([(x["key"], x["at_ms"]) for x in got] == sorted(used.items(), key=lambda x: -x[1]), f"recents {got}")
        check(json.loads((new / "zoom.json").read_text()) == float(values.get("ui-zoom", 9)), "zoom")
    ids = os.listdir(old / "workspaces")
    ids.remove("stray.json")
    want, rust, blood = readings(RUST, old, ids), readings(RUST, new, ids), readings(BLOOD, new, ids)
    want["top"][0] = switched_off(want["top"][0])
    absent = {"screenshot_dirs", *GONE} - json.loads((old / "config.json").read_text()).keys()
    for side in want, rust, blood:
        side["top"][0] = {k: v for k, v in side["top"][0].items() if k not in absent}
    check(want == rust, f"Rust reads\n  want {want}\n  got  {rust}")
    check(want == known(blood), f"Blood reads\n  want {want}\n  got  {known(blood)}")
    check(migrate(home) == "already copied", "copied twice")
    shutil.rmtree(home)


def expected(home):
    migrate(home, "want")
    return contents(home / "Library/Application Support/want")


def contents(new):
    return {str(p.relative_to(new)): p.read_bytes() for p in new.rglob("*") if p.is_file()}


def sample(name, seed=1):
    r = random.Random(seed)
    home = WORK / name
    old = old_folder(r, home)
    put(old, EXTRAS)
    Web(home, {"smallcast.recents": '{"App:a":5}', "ui-zoom": "1.1"}).close()
    return home, old, old.with_name("smallcast-blood")


def none_or_all(new, want):
    """Before any restart: nothing at all, or everything with some of it still to be moved into place."""
    found = contents(new) if new.exists() else {}
    if not (new / "migration").exists():
        check(not any((new / name).exists() for name in DATA), f"part of the data: {sorted(found)}")
        return "none"
    waiting = {k.removeprefix("migration/data/"): v for k, v in found.items() if k.startswith("migration/data/")}
    placed = {k: v for k, v in found.items() if not k.startswith(("migration/data/", "migration."))}
    check(not waiting.keys() & placed.keys() and waiting | placed == want, f"part of the data: {sorted(found)}")
    return "all, being moved" if (new / "migration/data").exists() else "all"


def kill_when_copied(argv, new):
    # A full pipe holds the program at writing its report, so it cannot end before the kill.
    read, write = os.pipe()
    os.set_blocking(write, False)
    for size in 65536, 1:
        with contextlib.suppress(BlockingIOError):
            while True:
                os.write(write, bytes(size))
    os.set_blocking(write, True)
    run = subprocess.Popen(argv, stdout=write)
    try:
        deadline = time.monotonic() + 60
        while not (new / "migration").exists() or (new / "migration/data").exists():
            check(run.poll() is None and time.monotonic() < deadline, f"{new.name} was never copied")
            time.sleep(0.001)
    finally:
        run.kill()
        run.wait()
        os.close(read)
        os.close(write)
    return run


def killed():
    home, old, first = sample("killed")
    before, want = state(old), expected(home)
    took = time.monotonic()
    migrate(home, "timed")
    took = time.monotonic() - took

    def once(n):
        r = random.Random(n)
        name = f"kill-{n}"
        new = first.with_name(name)
        seen = []
        for _ in range(r.choice([1, 1, 2])):
            if n >= KILLS:
                run = kill_when_copied(command(home, name), new)
            else:
                run = subprocess.Popen(command(home, name), stdout=subprocess.DEVNULL)
                if n % 3 == 0:
                    while run.poll() is None and not (new / "migration").exists():
                        pass
                    time.sleep(r.random() * took / 40)
                else:
                    time.sleep(r.random() * took)
                run.kill()
                run.wait()
            landed = run.returncode == -signal.SIGKILL
            check(landed or (n < KILLS and run.returncode == 0), f"{name}: exit {run.returncode}")
            found = none_or_all(new, want)
            check(n < KILLS or found == "all", f"{name}: {found} after the copy")
            if landed:
                seen.append(found)
        migrate(home, name)
        check(contents(new) == want, f"after a restart: {sorted(contents(new))}")
        shutil.rmtree(new)
        return seen

    with ThreadPoolExecutor(2) as pool:
        seen = Counter(x for s in pool.map(once, range(KILLS + KILLS // 6)) for x in s)
    check(state(old) == before, "the old data changed")
    check(len(seen) == 3, f"some state was never hit: {dict(seen)}")
    return f"{sum(seen.values())} kills that landed, found {dict(seen)}"


def racing():
    home, old, _ = sample("racing")
    counts = Counter()
    for n in range(40):
        new = old.with_name(f"race-{n}")
        want = len(json.loads((old / "clipboard.json").read_text())) if (old / "clipboard.json").exists() else 0

        def start(who):
            said = migrate(home, new.name)
            ops(BLOOD, new, [{"op": "clip_record", "text": f"new {who}"}])
            return said if isinstance(said, str) else "copied"

        with ThreadPoolExecutor(4) as pool:
            said = Counter(pool.map(start, range(4)))
        check(said == {"copied": 1, "already copied": 3}, f"round {n}: {said}")
        counts += said
        check(len(json.loads((new / "clipboard.json").read_text())) == want + 4, f"round {n}: the new app's data was lost")
        whole(old, new, ["clipboard.json"])
    return f"40 rounds of 4 starts: {dict(counts)}"


def old_app_writing():
    home, old, _ = sample("writing")
    ops(RUST, old, [{"op": "clip_clear"}])
    script = []
    for n in range(500):
        script += [{"op": "create_snippet", "name": str(n), "text": "x" * 3000}, {"op": "clip_record", "text": f"{n} " * 400}]
        script += [{"op": "append", "events": [event(random.Random(n))]}, {"op": "set_config", "screenshot_dirs": ["/a"] * (n % 9)}]
    (home / WEB).unlink()
    web = f"""
import sqlite3, sys, time
db = sqlite3.connect({str(home / WEB)!r}, isolation_level=None)
db.execute("PRAGMA journal_mode=WAL"); db.execute("PRAGMA wal_autocheckpoint=3")
db.execute("CREATE TABLE ItemTable (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB NOT NULL ON CONFLICT FAIL)")
n = 0
while True:
    n += 1
    for k, v in [("smallcast.recents", '{{"App:a":%d}}' % n), ("pad", "y" * (n % 7000))]:
        db.execute("INSERT INTO ItemTable VALUES (?, ?)", (k, v.encode("utf-16-le")))
    if n == 1: print("ready", flush=True)
    time.sleep(0.02)
"""
    for tail in "-wal", "-shm":
        Path(f"{home / WEB}{tail}").unlink(missing_ok=True)
    browser = subprocess.Popen([sys.executable, "-c", web], stdout=subprocess.PIPE)
    browser.stdout.readline()
    before = json.loads((old / "workspaces/w1/snippets.json").read_text())
    copies = []
    try:
        with ThreadPoolExecutor(1) as pool:
            writer = pool.submit(ops, RUST, old, script, timeout=600)
            while not writer.done():
                report = migrate(home, f"copy-{len(copies)}")
                check(report["problems"] == [], f"{report['problems']}")
                copies.append(old.with_name(f"copy-{len(copies)}"))
            check(not any(x == {"error": True} for x in writer.result()), "the old app's writes failed")
    finally:
        browser.kill()
        browser.wait()
    final = json.loads((old / "workspaces/w1/snippets.json").read_text())
    log = (old / "analytics.jsonl").read_bytes()
    check(len(final) == len(before) + 500, "the old app lost writes")
    sizes = set()
    for new in copies:
        got = json.loads((new / "workspaces/w1/snippets.json").read_text())
        check(got == final[: len(got)], "snippets are not a moment of the old app")
        clips = [int(e["text"].split()[0]) for e in json.loads((new / "clipboard.json").read_text())]
        check(clips == list(range(clips[0], clips[-1] - 1, -1)) if clips else True, f"clipboard {clips}")
        check(log.startswith((new / "analytics.jsonl").read_bytes()), "events are not a moment of the old app")
        check(json.loads((new / "recents.json").read_text())[0]["at_ms"] > 0, "recents")
        sizes.add(len(got))
    check(len(sizes) > 5, "the copies and the writes did not overlap")
    return f"{len(copies)} copies during 2000 writes, {len(sizes)} different moments"


def full_disk():
    home, old, first = sample("full")
    big = random.Random(1)
    dump(big, old / "clipboard.json", [{"id": str(n), "text": "x" * 900, "copied_at": OLD} for n in range(200)])
    before, want = state(old), expected(home)

    def limited(size):
        def prepare():
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))

        return {"preexec_fn": prepare, "restore_signals": False}

    def attempt(new, options):
        done = subprocess.run([*command(home)[:2], new, home], capture_output=True, text=True, timeout=60, **options)
        check(done.returncode in (0, 1), f"exit {done.returncode}: {done.stderr}")
        if done.returncode == 1:
            check(not new.exists() or not contents(new), f"a full disk left {list(contents(new))}")
        return done.returncode == 1

    failed = 0
    sizes = [0, 1, 100, 500, 1000, 4000, 5000, 20_000, 100_000, 150_000]
    for size in sizes:
        new = first.with_name(f"limit-{size}")
        failed += attempt(new, limited(size))
        migrate(home, new.name)
        check(contents(new) == want, f"after a limit of {size}")
    check(failed == len(sizes), f"only {failed} limits were hit")
    disks = 0
    if sys.platform == "linux" and ROOT:
        disk = WORK / "disk"
        disk.mkdir()
        for pages in range(1, 60, 3):
            subprocess.run(["mount", "-t", "tmpfs", "-o", f"size={pages * 4096}", "tmpfs", disk], check=True)
            try:
                hit = attempt(disk / "new", {})
                disks += hit
                subprocess.run(["mount", "-o", "remount,size=4m", disk], check=True)
                subprocess.run([*command(home)[:2], disk / "new", home], check=True, capture_output=True)
                check(contents(disk / "new") == want, f"after a disk of {pages} pages")
            finally:
                subprocess.run(["umount", disk], check=True)
        check(disks > 10, f"only {disks} disks were full")
    check(state(old) == before, "the old data changed")
    return f"{failed} file size limits and {disks} full disks"


def replaced(a, b):
    return lambda data: re.sub(a, b, data, count=1)


DAMAGE = {
    "cut": lambda data: data[: len(data) // 2 + 1],
    "empty": lambda data: b"",
    "zeros": lambda data: b"\0" * len(data),
    "not UTF-8": lambda data: data[:-2] + b"\xff" + data[-2:],
    "field missing": replaced(b'"(id|active_workspace)"', b'"other"'),
    "wrong type": replaced(b'"(id|active_workspace)": *"[^"]*"', rb'"\1": 5'),
    "lone surrogate": replaced(b'"(id|active_workspace)": *"[^"]*"', rb'"\1": "\\ud800"'),
}


def damaged_files():
    home, old, _ = sample("damaged")
    dump(random.Random(1), old / "workspaces/w1/snippets.json", [item(random.Random(1), 1, "text")])
    dump(random.Random(1), old / "workspaces/w1/quicklinks.json", [item(random.Random(1), 1, "url")])
    dump(random.Random(1), old / "clipboard.json", [{"id": "c", "text": "t", "copied_at": OLD}])
    names = ["config.json", *TOP, "workspaces/w1/snippets.json", "workspaces/w1/quicklinks.json"]
    cases = 0
    for name in names:
        good = (old / name).read_bytes()
        kinds = DAMAGE | {"folder": None, "dead link": None, "unreadable": None}
        for kind, damage in kinds.items():
            if name == "analytics.jsonl" and kind not in ["not UTF-8", "folder", "dead link", "unreadable"]:
                continue
            if name == "recommender_state.json" and kind in ["field missing", "wrong type", "lone surrogate"]:
                continue
            (old / name).unlink()
            options = {}
            if kind == "folder":
                (old / name).mkdir()
            elif kind == "dead link":
                (old / name).symlink_to("nowhere")
            else:
                (old / name).write_bytes(damage(good) if damage else good)
            new = old.with_name(f"damaged-{cases}")
            if kind == "unreadable":
                content = (old / name).read_bytes()
                (old / name).chmod(0)
                if ROOT:
                    new.mkdir()
                    os.chown(new, 65534, 65534)
                    options = {"user": 65534, "group": 65534, "extra_groups": []}
            before = state(old)
            report = migrate(home, new.name, **options)
            check(state(old) == before, f"{name}, {kind}: the old data changed")
            check([p["path"] for p in report["problems"]] == [name], f"{name}, {kind}: {report}")
            if damage:
                check((new / "migration/kept" / name).read_bytes() == damage(good), f"{name}, {kind}: not kept")
            check(name == "config.json" or not (new / name).exists(), f"{name}, {kind}: replaced")
            if kind == "unreadable":
                (old / name).chmod(0o600)
                check((old / name).read_bytes() == content, f"{name}, {kind}: the old content changed")
            whole(old, new, [name])
            check(json.loads((new / "migration/report.json").read_text()) == report, "the saved report differs")
            check(migrate(home, new.name) == "already copied", f"{name}, {kind}: copied twice")
            if (old / name).is_dir():
                (old / name).rmdir()
            else:
                (old / name).unlink()
            (old / name).write_bytes(good)
            cases += 1
    (old / "link").symlink_to(home)
    report = migrate(home, "link")
    check([p["path"] for p in report["problems"]] == ["link"], f"unknown link: {report}")
    return f"{cases + 1} cases"


def sqlite_reads(path):
    with tempfile.TemporaryDirectory(dir=WORK) as base:
        for tail in "", "-wal":
            if Path(f"{path}{tail}").exists():
                shutil.copy(f"{path}{tail}", f"{base}/db{tail}")
        try:
            rows = sqlite3.connect(f"{base}/db").execute("SELECT key, value FROM ItemTable WHERE key IN ('smallcast.recents', 'ui-zoom')")
            values = {k: v.decode("utf-16-le") for k, v in rows}
            out = {"zoom": values["ui-zoom"]} if "ui-zoom" in values else {}
            if "smallcast.recents" in values:
                used = sorted(json.loads(values["smallcast.recents"]).items(), key=lambda x: -x[1])
                out["recents"] = json.dumps([{"key": k, "at_ms": v} for k, v in used], ensure_ascii=False, separators=(",", ":"))
            return out
        except (sqlite3.Error, ValueError, AttributeError):
            return None


def damaged_web():
    home, old, first = sample("web")
    path = home / WEB
    Web(home, {"smallcast.recents": '{"App:a":5}'} | {f"k{n}": "v" * n * 9 for n in range(60)}, WEB + "x").writer.kill()
    time.sleep(0.1)
    main, log = Path(f"{path}x").read_bytes(), Path(f"{path}x-wal").read_bytes()
    r = random.Random(1)
    flip = lambda data, n: bytes(b ^ r.randrange(256) if r.random() < n / len(data) else b for b in data)
    cases = [(None, None), (b"", b""), (b"junk", b""), (main, b"junk"), (main[:100], log), (main, log[:5000]), (b"", log)]
    cases += [(flip(main, 9), log) for _ in range(20)] + [(main, flip(log, r.choice([3, 40]))) for _ in range(40)]
    whole_db = WORK / "whole.sqlite3"
    whole_db.write_bytes(main)
    Path(f"{whole_db}-wal").write_bytes(log)
    subprocess.run([sys.executable, "-c", f"import sqlite3; sqlite3.connect({str(whole_db)!r}).execute('PRAGMA journal_mode=DELETE')"], check=True)
    cases += [(flip(whole_db.read_bytes(), r.choice([5, 200])), b"") for _ in range(60)]
    bad = [["smallcast.recents", v] for v in ["[]", "{", '{"a":"b"}', '{"a":-1}', ""]] + [["ui-zoom", v] for v in ["x", "0", "-1", ""]]
    said = Counter()
    for tail in "", "-wal", "-shm":
        Path(f"{path}{tail}").unlink(missing_ok=True)
    for n, (db, wal) in enumerate(cases):
        for tail, data in ("", db), ("-wal", wal):
            Path(f"{path}{tail}").unlink(missing_ok=True)
            if data is not None:
                Path(f"{path}{tail}").write_bytes(data)
        new = first.with_name(f"web-{n}")
        report = migrate(home, new.name)
        whole(old, new)
        want, got = sqlite_reads(path), {n: (new / f"{n}.json").read_text() for n in ["recents", "zoom"] if (new / f"{n}.json").exists()}
        if report["problems"]:
            said["reported, though SQLite reads it" if want else "reported"] += 1
        else:
            check(want is not None, f"case {n}: read what SQLite cannot: {got}")
            check(got == want, f"case {n}\n  want {want}\n  got  {got}")
            said["read as SQLite does"] += 1
    for tail in "", "-wal":
        Path(f"{path}{tail}").unlink(missing_ok=True)
    for n, (key, value) in enumerate(bad):
        other = {"ui-zoom": "1.5", "smallcast.recents": '{"App:a":5}'}
        Web(home, other | {key: value}).close()
        new = first.with_name(f"value-{n}")
        report = migrate(home, new.name)
        whole(old, new)
        check(len(report["problems"]) == 1 and "`" + key in report["problems"][0]["why"], f"{key}={value!r}: {report}")
        check((new / "recents.json").exists() != (new / "zoom.json").exists(), f"{key}={value!r} took the other with it")
        for tail in "", "-wal", "-shm":
            Path(f"{path}{tail}").unlink(missing_ok=True)
    return f"{len(cases) + len(bad)} databases: {dict(said)}, {len(bad)} bad values reported"


def paused_at_the_log(home, new, meanwhile, log):
    wal, empty = Path(f"{home / WEB}-wal"), Path(f"{home / WEB}-empty")
    wal.unlink(missing_ok=True)
    os.mkfifo(wal)
    run = subprocess.Popen(command(home, new.name), stdout=subprocess.PIPE, text=True)
    opened = threading.Event()

    def release():
        with contextlib.suppress(subprocess.TimeoutExpired):
            run.wait(60)
        if not opened.is_set():
            run.kill()
            run.wait()
            os.close(os.open(wal, os.O_RDONLY | os.O_NONBLOCK))

    watcher = threading.Thread(target=release)
    watcher.start()
    try:
        # A blocking open: on macOS a polled non-blocking one can reach the reader before it waits, which then reads nothing.
        pipe = os.open(wal, os.O_WRONLY)
        opened.set()
        check(run.poll() is None, "the log was never read")
        empty.write_bytes(b"")
        empty.replace(wal)
        meanwhile()
        with open(pipe, "wb") as out:
            out.write(log)
        return json.loads(run.communicate(timeout=60)[0])
    finally:
        run.kill()
        run.wait()
        watcher.join()


def web_checkpoint():
    home, _, first = sample("checkpoint")
    path = home / WEB
    for tail in "", "-wal", "-shm":
        Path(f"{path}{tail}").unlink(missing_ok=True)
    db = sqlite3.connect(path, isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA wal_autocheckpoint=0")
    db.execute("CREATE TABLE ItemTable (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB NOT NULL ON CONFLICT FAIL)")

    def used(name):
        value = json.dumps({name: 1}).encode("utf-16-le")
        db.execute("INSERT INTO ItemTable VALUES ('smallcast.recents', ?)", (value,))

    used("first")
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    first_main = path.read_bytes()
    used("before")
    log = Path(f"{path}-wal").read_bytes()
    used("after")
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    main = path.read_bytes()
    db.close()
    path.write_bytes(first_main)
    new = first.with_name("checkpoint")
    said = paused_at_the_log(home, new, lambda: path.write_bytes(main), log)
    check(said["problems"] == [], f"{said}")
    got = [x["key"] for x in json.loads((new / "recents.json").read_text())]
    check(got == ["after"], f"an old log over a newer database was taken: {got}")
    return "a checkpoint between two reads is read again"


def marker_refused():
    home, old, new = sample("refused")
    before = state(old)

    def another_start_wins():
        (new / "migration").mkdir()
        (new / "migration/report.json").write_text("{}")

    said = paused_at_the_log(home, new, another_start_wins, b"")
    check(said == "already copied", f"{said}")
    check(os.listdir(new) == ["migration"], f"data in place without this start's finished marker: {os.listdir(new)}")
    check(state(old) == before, "the old data changed")
    return "nothing is in place before the finished marker"


def not_first():
    home, old, new = sample("later")
    check(migrate(home, "gone/deeper") and (old.with_name("gone") / "deeper/config.json").exists(), "a missing parent")
    for name in DATA:
        target = old.with_name(f"own-{name}")
        target.mkdir()
        (target / name).write_text("mine")
        check(migrate(home, target.name) == "has own data", f"{name} was not respected")
        check(contents(target) == {name: b"mine"}, f"{name}: changed")
    report = migrate(home)
    ops(BLOOD, new, [{"op": "clip_clear"}, {"op": "create_snippet", "name": "new", "text": "t"}, {"op": "clear_events"}])
    after = contents(new)
    check(migrate(home) == "already copied" and contents(new) == after, "a later start changed the new data")
    shutil.rmtree(old)
    check(migrate(home) == "already copied" and migrate(home, "fresh") == "no old data", "no old folder")
    check(not old.with_name("fresh").exists(), "made a folder for nothing")
    return "ok"


def timed(case, *args):
    began = time.monotonic()
    try:
        said, why = case(*args), None
    except Mismatch as e:
        said, why = None, str(e)
    return said, why, began, time.monotonic()


def main(only):
    # Longest first; the seeded folders fill whatever workers are left.
    cases = [killed, old_app_writing, damaged_web, racing, damaged_files, full_disk, web_checkpoint, marker_refused, not_first]
    failed = 0
    with ProcessPoolExecutor(JOBS, mp_context=multiprocessing.get_context("fork")) as pool:
        jobs = {pool.submit(timed, c): c.__name__ for c in cases if not only or c.__name__ in only}
        if not only or "seeds" in only:
            jobs |= {pool.submit(timed, folder, n): "seeds" for n in range(SEEDS)}
        left, results = Counter(jobs.values()), {}
        for job in as_completed(jobs):
            name = jobs[job]
            results.setdefault(name, []).append(job.result())
            left[name] -= 1
            if left[name]:
                continue
            said, why, began, ended = zip(*results[name])
            why = [w for w in why if w]
            failed += bool(why)
            said = f"FAILED {why[0][:3000]}" if why else f"{SEEDS} folders" if name == "seeds" else said[0]
            print(f"{name}: {said} ({max(ended) - min(began):.0f} s)", flush=True)
    if failed:
        print(f"kept: {WORK}")
        sys.exit(1)
    shutil.rmtree(WORK)


main(sys.argv[6:])
