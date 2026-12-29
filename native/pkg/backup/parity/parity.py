import copy
import hashlib
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit(f"parity.py needs Python 3.10 or newer, not {sys.version.split()[0]}")

SEEDS = int(sys.argv[3]) if len(sys.argv) > 3 else 200
WORK = Path(tempfile.mkdtemp(prefix="parity-")).resolve()
BLOOD, RUST = (shutil.copy(program, WORK / name) for program, name in zip(sys.argv[1:3], ["blood", "rust"]))
MAC = sys.platform == "darwin"
if MAC:
    # /usr/bin/git looks the real one up on every call, and slowly when HOME is new.
    real = subprocess.run(["xcrun", "-f", "git"], capture_output=True, text=True, check=True).stdout.strip()
    os.environ["PATH"] = f"{Path(real).parent}:{os.environ['PATH']}"
GIT = shutil.which("git")
JOBS = 8
MARK = "pr1vate"
# What the Rust version backs up and this one must not. Its data folder in a comparison has none of it, and otherwise the two must agree.
PRIVATE = re.compile(r"lock|backup_state\.json|clipboard\.json|recommender_state\.json|migration/.*|workspaces/[^/]+/snippets\.private\.json|.*\.damaged-[^/]*|.*\.corrupt")
IGNORED = b"/lock\n/backup_state.json\n/clipboard.json\n/recommender_state.json\n/migration\n/workspaces/*/snippets.private.json\n*.damaged-*\n*.corrupt\n"
THEIR_IGNORES = ["# Managed by smallcast \u2014 do not edit.\n.backup-git/\napps_cache.json\nicons/\n*.tmp\n".encode() + end for end in (b"", b"analytics.jsonl\n")]
OUR_IGNORES = [text.replace(b"apps_cache", IGNORED + b"apps_cache") for text in THEIR_IGNORES]
ME = "[user]\nname = smallcast\nemail = smallcast@local\n"


def blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class Mismatch(Exception):
    pass


class Hung(Mismatch):
    pass


def check(ok, what):
    if not ok:
        raise Mismatch(what)


def session(pid):
    try:
        return os.getsid(pid)
    except OSError:
        return None


def end(child, what, seconds=100):
    try:
        return child.communicate(timeout=seconds)
    except subprocess.TimeoutExpired:
        # By session: the Blood version starts each git in its own process group. The child is not reaped yet, so its number is still its own.
        while left := [p for p in map(int, subprocess.check_output(["ps", "-axo", "pid="]).split()) if p != child.pid and session(p) == child.pid]:
            for pid in left:
                kill(pid)
            time.sleep(0.01)
        child.kill()
        child.communicate()
        raise Hung(f"{what} still ran after {seconds}s")


def kill(pid):
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def running(base):
    # Every program here has a path under `base` in its arguments or its environment.
    listed = subprocess.check_output(["ps", "-axEww" if MAC else "axeww", "-o", "pid=,command="]).decode(errors="replace")
    return [line for line in listed.splitlines() if f"{base}/" in line]


def guarded(name, base, work):
    try:
        work()
        why = None
    except (Mismatch, OSError, LookupError, ValueError, subprocess.SubprocessError) as e:
        why = f"{name}: {type(e).__name__} {e}"
    # What a killed app had started may need a moment to end by itself.
    for _ in range(50):
        if not (left := running(base)):
            return why
        time.sleep(0.1)
    for line in left:
        kill(int(line.split()[0]))
    return f"{why or name}\n  left running: {[line[:200] for line in left]}"


def git(*args, **how):
    return git_bytes(*args, **how).decode()


def git_bytes(*args, env=None, strict=True):
    env = env or {"HOME": str(WORK), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file"}
    child = subprocess.Popen([GIT, *args], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    out, err = end(child, f"git {args}")
    check(child.returncode == 0 or not strict, f"git {args}: {err.decode()}")
    return out


class Machine:
    def __init__(self, world, name, settings=ME):
        self.world = world
        self.program = world.program
        self.saving = False
        self.name = name
        self.home = world.base / name
        self.root = self.home / "smallcast"
        self.repo = self.root / ".backup-git"
        self.home.mkdir()
        self.root.mkdir(mode=0o700)
        self.settings(settings)
        self.config = {
            "enabled": True, "remote": str(world.remote), "branch": "main", "include_analytics": False, "last_synced_ms": None,
            "last_error": None, "auto_interval_min": 10,
        }
        if MAC:
            (self.home / "Library").mkdir()
            (self.home / "Library/Application Support").symlink_to(self.home)

    def settings(self, text):
        (self.home / ".gitconfig").write_text(text)

    def env(self, **more):
        # Only local remotes: git itself refuses every other kind.
        return {
            "HOME": str(self.home), "XDG_DATA_HOME": str(self.home), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_ALLOW_PROTOCOL": "file",
        } | more

    def start(self, op, count=0, env={}, ask={}, **config):
        script = json.dumps({"op": op, "root": str(self.root), "count": count, "config": self.config | config} | ask)
        self.before = self.program == BLOOD and not self.saving and self.own()
        return subprocess.Popen(
            [self.program, script], env=self.env(**env), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, start_new_session=True,
        )

    def finish(self, child, op, seconds=100):
        out, err = end(child, f"{Path(self.program).name} {self.name} {op}", seconds)
        check(child.returncode == 0, f"{Path(self.program).name} {self.name} {op} exited {child.returncode}: {err}")
        if self.program == BLOOD:
            check(MARK not in out or op == "list", f"{op} says something private: {out}")
            self.kept(op)
            self.world.leaks(f"{self.name} {op}")
        else:
            self.world.seen()
        return json.loads(out)

    def run(self, op, **how):
        return self.finish(self.start(op, **how), op)

    def ok(self, op, **how):
        result = self.run(op, **how)
        check(not failed(result), f"{Path(self.program).name} {self.name} {op}: {result}")
        return result

    def fails(self, op, why="", **how):
        result = self.run(op, **how)
        check(failed(result) and why in result["error"], f"{Path(self.program).name} {self.name} {op}: {result}, not {why!r}")
        return result["error"]

    def git(self, *args, **how):
        return git("-C", self.root, "--git-dir", self.repo, "--work-tree", self.root, *args, env=self.env(), **how)

    def copied(self, base):
        shutil.copytree(self.world.base, base, symlinks=True)
        m = copy.copy(self)
        m.world = copy.copy(self.world)
        m.world.base, m.world.remote = base, base / "remote.git"
        m.home = base / self.name
        m.root = m.home / "smallcast"
        m.repo = m.root / ".backup-git"
        m.config = self.config | {"remote": str(m.world.remote)}
        m.git("remote", "set-url", "origin", m.world.remote)
        return m

    def join(self):
        # The old app has no way to connect a second machine to a remote in use, so this does it by hand.
        git("clone", "--quiet", "--separate-git-dir", self.repo, self.world.remote, self.home / "clone", env=self.env())
        for path in (self.home / "clone").iterdir():
            path.rename(self.root / path.name)

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False)).encode())

    def read(self, name):
        return (self.root / name).read_bytes().decode()

    def load(self, name):
        return json.loads(self.read(name))

    def everything(self, pattern="*"):
        found = (p for p in self.root.rglob(pattern) if p.is_file())
        return {str(p.relative_to(self.root)): p.read_bytes() for p in sorted(found) if ".backup-git" not in p.parts and p.name != ".git"}

    def files(self):
        return {name: data for name, data in self.everything().items() if not PRIVATE.fullmatch(name)}

    def secrets(self):
        if self.program == BLOOD:
            self.write("clipboard.json", items(f"{MARK} clip {self.name}"))
            self.write("recommender_state.json", {"items": {f"snippet:{MARK}": 1}})
            self.write("config.json.damaged-1", MARK)
            self.write(HIDDEN, hidden(f"{MARK} {self.name}"))

    def own(self):
        """The text of every live snippet that is sensitive here, and the files that no backup may touch."""
        texts = {}
        for name, data in self.everything("snippets*.json").items():
            try:
                texts |= {x["text"]: bool(x.get("sensitive")) for x in json.loads(data) if not x["deleted"]}
            except (ValueError, TypeError):
                pass
        files = {n: d for n, d in self.everything().items() if PRIVATE.fullmatch(n) and "snippets" not in n and n != "backup_state.json"}
        return texts, files

    def kept(self, op):
        if self.saving or op == "churn":
            return
        (texts, files), (now, now_files) = self.before, self.own()
        lost = {t for t, sensitive in texts.items() if sensitive} - now.keys()
        check(not lost or op in ("change", "delete"), f"{self.name} {op} lost sensitive snippets: {lost}")
        check(files == now_files, f"{self.name} {op} changed private files: {files.keys() ^ now_files.keys() or 'their text'}")

    def sound(self):
        for name, data in self.everything("*.json").items():
            try:
                json.loads(data)
            except ValueError as e:
                raise Mismatch(f"{self.name}: {name} is damaged ({e}): {data.decode()}")

    def tidy(self):
        left = [str(p) for p in [self.repo / "merge", *self.repo.glob("worktrees/*"), *self.repo.rglob("*.lock")] if p.exists()]
        check(not left, f"left behind: {left}")


class World:
    def __init__(self, base, program):
        self.base = base
        self.program = program
        self.marks = [MARK]
        self.public = set()
        base.mkdir(parents=True)
        self.remote = base / "remote.git"
        git("init", "--quiet", "--bare", "--initial-branch=main", self.remote)

    def machine(self, name, settings=ME, joined=False):
        m = Machine(self, name, settings)
        if joined:
            m.join()
            m.secrets()
        return m

    def objects(self):
        # Every object the remote holds, whether or not a commit leads to it.
        data = git_bytes("--git-dir", self.remote, "cat-file", "--batch-all-objects", "--unordered", "--batch")
        at, found = 0, {}
        while at < len(data):
            end = data.index(b"\n", at)
            sha, _, size = data[at:end].decode().split(" ")
            found[sha] = data[end + 1 : end + 1 + int(size)]
            at = end + 2 + int(size)
        return found

    def seen(self):
        # Pushed by the Rust version, or before it was private.
        if self.remote.exists():
            self.public |= self.objects().keys()

    def leaks(self, what):
        if not self.remote.exists():
            return
        for sha, data in self.objects().items():
            if sha not in self.public:
                found = [mark for mark in self.marks if mark.encode() in data]
                check(not found, f"{what} pushed {found} in {sha}: {data[:2000]}")

    def first(self, settings=ME):
        m = self.machine("a", settings)
        store_files(m)
        return m

    def two(self, settings=ME):
        a = self.first()
        a.ok("init")
        return a, self.machine("b", settings, joined=True)

    def names(self, branch="main"):
        return git("--git-dir", self.remote, "ls-tree", "-r", "-z", "--name-only", branch, strict=False).split("\0")[:-1]

    def show(self, name, branch="main"):
        return git("--git-dir", self.remote, "show", f"{branch}:{name}")

    def plant(self, **files):
        # Straight into the remote: some names cannot be next to each other on this disk.
        env = {
            "HOME": str(self.base), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1", "GIT_DIR": str(self.remote), "GIT_INDEX_FILE": str(self.base / "index"),
            "GIT_WORK_TREE": str(self.base), "GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "core.precomposeunicode", "GIT_CONFIG_VALUE_0": "false",
            "GIT_CONFIG_KEY_1": "core.ignorecase", "GIT_CONFIG_VALUE_1": "false",
        }
        (self.base / ".gitconfig").write_text(ME)
        git("read-tree", "main", env=env)
        for name, text in files.items():
            (self.base / "text").write_text(text)
            blob = git("hash-object", "-w", "--no-filters", self.base / "text", env=env).strip()
            git("update-index", "--add", "--cacheinfo", f"100644,{blob},{name}", env=env)
        commit = git("commit-tree", "-p", "main", "-m", "planted", git("write-tree", env=env).strip(), env=env).strip()
        git("update-ref", "refs/heads/main", commit, env=env)

    def commits(self):
        return int(git("--git-dir", self.remote, "rev-list", "--count", "main"))

    def history(self):
        log = git("--git-dir", self.remote, "log", "--all", "--topo-order", "--raw", "--root", "--no-abbrev", "--no-renames", "--format=%an %ae %cn %ce %D %s")
        for ours, theirs in zip(OUR_IGNORES, THEIR_IGNORES):
            log = log.replace(blob_id(ours), blob_id(theirs))
        return re.sub(r"\d{4}-\d\d-\d\d \d\d:\d\d", "TIME", log)


def failed(result):
    return isinstance(result, dict) and "error" in result


def items(*names):
    # What both a snippet and a clipboard entry need.
    old = {"created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z", "copied_at": "2026-01-01T00:00:00Z", "deleted": False, "char_count": 1}
    return [{"id": n, "name": n, "text": f"text of {n}", "rev": 1} | old for n in names]


SNIPPETS = "workspaces/p/snippets.json"
HIDDEN = "workspaces/p/snippets.private.json"
LINKS = "workspaces/p/quicklinks.json"


def hidden(*names, after="one"):
    return [x | {"sensitive": True, "placed_after": after} for x in items(*names)]


def store_files(m):
    workspace = {"id": "p", "name": "P", "color": "c"}
    m.write("config.json", {"active_workspace": "p", "workspaces": [workspace], "a": 1, "b": 2, "c": 3, "d": 4, "screenshot_dirs": []})
    m.write(SNIPPETS, items("one", "two", "three"))
    m.write(LINKS, [])
    m.secrets()


def as_theirs(files):
    text = files.get(".gitignore")
    if text is None:
        return files
    check(text in OUR_IGNORES, f"ignores {text}")
    return files | {".gitignore": THEIR_IGNORES[OUR_IGNORES.index(text)]}


def compare(what, theirs, ours):
    (a, x), (b, y) = theirs, ours
    if failed(x) and failed(y) and not x["error"].startswith("Remote"):
        x = y = "refused"
    if isinstance(x, dict) and "remote" in x and isinstance(y, dict) and "remote" in y:
        x, y = (r | {"remote": r["remote"] and Path(r["remote"]).name} for r in (x, y))
    check(x == y, f"{what}\n  want {theirs[1]}\n  got  {ours[1]}")
    check(a.files() == as_theirs(b.files()), f"{what}: files\n  want {a.files()}\n  got  {b.files()}\n  after {theirs[1]} and {ours[1]}")
    check(a.world.history() == b.world.history(), f"{what}: remote history\n  want {a.world.history()}\n  got  {b.world.history()}")


TEXTS = ["plain", "déjà vu", "日本 😀", 'say "hi"', "two\nlines", "back\\slash", "<<<<<<< HEAD", ""]
EDITS = ["snippet", "snippet", "change", "change", "config", "clip", "theme", "drop_theme", "analytics", "recommender", "ignored", "crlf", "secret", "damaged"]


def edit(r, m):
    kind, number, text = r.choice(EDITS), r.randint(0, 999), r.choice(TEXTS)
    path = f"workspaces/{r.choice('ppw')}/{r.choice(['snippets', 'quicklinks'])}.json"
    old = m.load(path) if (m.root / path).exists() else []
    if kind == "snippet":
        old.insert(r.randint(0, len(old)), items(f"n{number}")[0] | {"text": text})
        m.write(path, old)
    elif kind == "change" and old:
        r.choice(old).update({"text": f"{text}{number}", "rev": number})
        m.write(path, old)
    elif kind == "config":
        m.write("config.json", m.load("config.json") | {r.choice("abcd"): number})
    elif kind in ("clip", "secret", "recommender", "damaged"):
        # Both agree only on what is not private.
        if m.program == BLOOD:
            edit_private(m, kind, number)
    elif kind == "theme":
        m.write(f"themes/{r.choice(['', 'é '])}{number % 5}.json", {"name": text, "n": number})
    elif kind == "drop_theme" and (m.root / "themes").exists():
        r.choice(sorted((m.root / "themes").iterdir())).unlink()
        if not list((m.root / "themes").iterdir()):
            (m.root / "themes").rmdir()
    elif kind == "analytics":
        m.write("analytics.jsonl", (m.read("analytics.jsonl") if (m.root / "analytics.jsonl").exists() else "") + f'{{"ts":{number}}}\n')
    elif kind == "ignored":
        m.write(f"icons/{number}.png", "x")
        m.write("half.json.tmp", "{")
    elif kind == "crlf":
        m.write("notes.txt", f"{number}\r\ntwo\n")


def edit_private(m, kind, number):
    if kind == "clip":
        m.write("clipboard.json", (items(f"{MARK} c{number}") + m.load("clipboard.json"))[:6])
    elif kind == "secret":
        m.write(HIDDEN, m.load(HIDDEN) + hidden(f"{MARK} s{number}", after=str(number)))
    elif kind == "recommender":
        m.write("recommender_state.json", {MARK: number})
    else:
        m.write(f"{SNIPPETS}.damaged-{number}", MARK)


class Pair:
    # The same machine in both worlds.
    def __init__(self, theirs, ours):
        self.both = (theirs, ours)
        self.overwritten = False

    def do(self, op, **config):
        theirs, ours = ((m, m.run(op, **config)) for m in self.both)
        compare(f"{ours[0].name} {op} {config or ''}", theirs, ours)
        return ours[1]

    def unreachable(self, op):
        for m in self.both:
            m.world.remote.rename(m.world.base / "away")
        theirs, ours = ((m, m.run(op)) for m in self.both)
        for m in self.both:
            (m.world.base / "away").rename(m.world.remote)
        compare(f"{ours[0].name} {op} without a remote", theirs, ours)
        check(op == "status" or failed(ours[1]), f"{op} worked without a remote")

    def clean(self):
        return self.do("status")["dirty_count"] == 0


OPS = {"sync": 9, "force": 2, "pull": 3, "status": 1, "unreachable": 2, "init": 1, "due": 2}


def step(r, a, b):
    pair, other = r.choice([(a, b), (b, a)])
    for _ in range(r.choice([0, 1, 1, 2, 3])):
        seed = r.random()
        for m in pair.both:
            edit(random.Random(seed), m)
    if pair.overwritten:
        # The two differ here on purpose: see `overwritten_remote`. A sync that finds no remote still commits, and Rust only pulls then.
        pair.unreachable("sync")
        pair.overwritten = failed(pair.do("pull"))
        return
    op = r.choices(list(OPS), list(OPS.values()))[0]
    if op in ("sync", "status"):
        pair.do(op)
    elif op == "pull" and pair.clean():
        pair.do("pull")
    elif op == "force":
        # Rust pushes only what a sync has committed: see `force_push_with_changes`.
        pair.do("sync")
        other.overwritten |= not failed(pair.do("force"))
    elif op == "unreachable":
        pair.unreachable(r.choice(["sync", "init", "status", "pull" if pair.clean() else "sync"]))
    elif op == "init":
        pair.do("init", **r.choice([{}, {"remote": "  "}, {"remote": str(WORK / "nowhere")}]))
        for m in pair.both:
            m.git("remote", "set-url", "origin", m.world.remote)
    elif op == "due":
        ago = r.choice([None, 0, 50, 70, 590, 610, 10**8])
        pair.do(
            "due", auto_interval_min=r.choice([0, 1, 10]), enabled=r.random() < 0.8, remote=r.choice(["x", "x", "x", " "]),
            last_synced_ms=None if ago is None else int(time.time() * 1000) - ago * 1000,
        )
    pair.do("status")


def sequence(seed):
    base = WORK / f"seed-{seed}"
    why = guarded(f"seed {seed}", base, lambda: play(random.Random(seed), base))
    if not why:
        shutil.rmtree(base)
    return why


def play(r, base):
    worlds = [World(base / side, program) for side, program in (("rust", RUST), ("blood", BLOOD))]
    a = Pair(*(w.first() for w in worlds))
    if r.random() < 0.3:
        a.do(r.choice(["status", "sync", "pull", "force", "due"]))
    analytics = r.random() < 0.4
    for m in a.both:
        m.config["include_analytics"] = analytics
    a.do("init")
    b = Pair(*(w.machine("b", joined=True) for w in worlds))
    for m in b.both:
        m.config["include_analytics"] = analytics
    for _ in range(r.randint(3, 6)):
        step(r, a, b)
    for pair in a, b:
        pair.both[1].sound()
        pair.both[1].tidy()


def worlds(base):
    return World(base / "rust", RUST), World(base / "blood", BLOOD)


def replace_backup(w):
    a = w.first()
    a.ok("init")
    b = w.machine("b")
    b.write("config.json", {"new": 1})
    b.fails("init", "Remote already has commits on `main`. Either start from an empty repo, or click Force Push")
    return a, b


def advice_after_full_remote(base):
    theirs, ours = worlds(base)
    _, b = replace_backup(theirs)
    b.fails("force", "src refspec main does not match any")
    _, b = replace_backup(ours)
    b.ok("force")
    check(ours.names() == [".gitignore", "config.json"] and ours.show("config.json") == b.read("config.json"), f"{ours.names()}")
    b.write("config.json", {"new": 2})
    b.ok("sync")


def overwritten_remote(base):
    theirs, ours = worlds(base)
    a, b = replace_backup(theirs)
    b.fails("sync")
    b.ok("force")
    a.ok("sync")
    check(not (a.root / SNIPPETS).exists(), "the Rust version no longer deletes what another machine left out")

    a, b = replace_backup(ours)
    b.ok("force")
    before = a.files()
    for _ in range(2):
        a.fails("sync", "Another machine replaced the backup.")
        check(a.files() == before, "a refused sync changed files")
    a.write("themes/mine.json", {})
    a.ok("pull")
    check(set(a.files()) == {".gitignore", "config.json", "themes/mine.json"}, f"{a.files().keys()}")
    a.ok("sync")
    b.ok("sync")
    check((b.root / "themes/mine.json").exists(), "the machines did not meet again")


def put_back_to_an_older_one(base):
    ours = worlds(base)[1]
    a = ours.first()
    a.ok("init")
    first = git("--git-dir", ours.remote, "rev-parse", "main").strip()
    a.write("themes/x.json", {})
    a.ok("sync")
    git("--git-dir", ours.remote, "update-ref", "refs/heads/main", first)
    a.fails("sync", "Another machine replaced the backup.")
    a.ok("pull")
    check(not (a.root / "themes/x.json").exists(), "did not take the older one")


def overwritten_then_put_back(base):
    ours = worlds(base)[1]
    a, b = replace_backup(ours)
    b.ok("force")
    a.fails("sync", "Another machine")
    a.ok("force")
    check(ours.show(SNIPPETS) == a.read(SNIPPETS), "Force Push did not restore the backup")
    b.fails("sync", "Another machine")


def force_push_with_changes(base):
    for w in worlds(base):
        a = w.first()
        a.ok("init")
        a.write(LINKS, items("new"))
        a.ok("force")
        check((w.show(LINKS) == a.read(LINKS)) == (w.program == BLOOD), f"{w.program}: {w.show(LINKS)}")


def force_push_is_leased(base):
    for w in worlds(base):
        a, b = w.two()
        b.write(LINKS, items("b"))
        b.ok("sync")
        a.write(LINKS, items("a"))
        a.fails("force", "stale info")
        check("text of b" in w.show(LINKS), "an unseen push was overwritten")


def pull_with_changes(base):
    for w in worlds(base):
        a, b = w.two()
        b.write("themes/x.json", {})
        b.ok("sync")
        a.write(LINKS, items("a"))
        if w.program == RUST:
            a.fails("pull", "You have unstaged changes")
        else:
            a.ok("pull")
            check((a.root / "themes/x.json").exists() and a.load(LINKS) == items("a"), "pull lost something")
            check(w.show(LINKS) == "[]", "pull pushed")


def analytics_turned_off(base):
    for w in worlds(base):
        a = w.first()
        a.write("analytics.jsonl", "one\n")
        a.ok("init", include_analytics=True)
        a.write("analytics.jsonl", "one\nprivate\n")
        a.ok("sync")
        check(("private" in w.show("analytics.jsonl")) == (w.program == RUST), f"{w.program}: {w.show('analytics.jsonl')!r}")
        check(a.read("analytics.jsonl") == "one\nprivate\n", "the log changed")
        check(w.program == RUST or a.ok("status")["dirty_count"] == 0, "the log still counts as a change")


def private_log_kept(base):
    for w in worlds(base):
        a, b = w.two()
        b.write("analytics.jsonl", "only on b\n")
        b.ok("sync")
        a.write("analytics.jsonl", "from a\n")
        a.ok("sync", include_analytics=True)
        b.write(LINKS, items("b"))
        b.ok("sync")
        check(b.read("analytics.jsonl") == ("from a\n" if w.program == RUST else "only on b\n"), f"{w.program}: {b.read('analytics.jsonl')}")
        check(w.show("analytics.jsonl") == "from a\n", "b's log was pushed")


def no_identity(base):
    for w in worlds(base):
        a, b = w.two("[user]\nuseConfigOnly = true\n")
        a.write("themes/a.json", {})
        a.ok("sync")
        b.write("themes/b.json", {})
        b.fails("sync", "Please tell me who you are") if w.program == RUST else b.ok("sync")


def branch_changed(base):
    for w in worlds(base):
        a = w.first()
        a.ok("init")
        a.write(LINKS, items("a"))
        if w.program == RUST:
            a.fails("sync", "couldn't find remote ref other", branch="other")
            a.fails("force", "src refspec other does not match any", branch="other")
        else:
            a.ok("sync", branch="other")
            check(w.show(LINKS, "other") == a.read(LINKS) and w.show(LINKS) == "[]", "wrong branch")
            check(a.ok("status", branch="other")["ahead"] == 0, "not up to date")


def branch_names(base):
    for w in worlds(base):
        a, b = w.two()
        b.write(LINKS, items("b"))
        b.ok("sync")
        a.write(LINKS, items("a"))
        a.fails("sync")
        for bad in ["a b", "main:x", "", "*", "x..y"]:
            for op in "sync", "pull", "force", "init":
                a.run(op, branch=bad) if w.program == RUST else a.fails(op, "Not a branch name", branch=bad)
        check("text of b" in w.show(LINKS), "the remote was overwritten")


def branch_vanished(base):
    for w in worlds(base):
        a = w.first()
        a.ok("init")
        git("--git-dir", w.remote, "update-ref", "-d", "refs/heads/main")
        a.write(LINKS, items("a"))
        if w.program == RUST:
            a.fails("sync", "couldn't find remote ref main")
        else:
            a.ok("sync")
            check(w.show(LINKS) == a.read(LINKS), "not backed up")


def remote_vanished(base):
    for w in worlds(base):
        a = w.first()
        a.ok("init")
        w.remote.rename(base / f"{Path(w.program).name}-gone")
        a.write(LINKS, items("a"))
        before = a.files()
        for op in "sync", "pull", "force", "init":
            a.fails(op, "does not appear to be a git repository")
            check(a.files() == before, f"{op} changed files")
        (base / f"{Path(w.program).name}-gone").rename(w.remote)
        a.ok("sync")
        check(w.show(LINKS) == a.read(LINKS), "not backed up")


def remote_runs_program(base):
    allowed = f"{ME}[protocol \"ext\"]\nallow = always\n"
    for w in worlds(base):
        a = w.first(allowed)
        mark = base / f"ran-{Path(w.program).name}"
        address = f"ext::touch {mark}"
        # Git's own rules refuse `ext::`, unless the user's settings allow it.
        why = a.fails("init", remote=address, env={"GIT_ALLOW_PROTOCOL": "file:ext"})
        check(mark.exists() == (w.program == RUST), f"{w.program}: {why}")
        for bad in ["--upload-pack=x", "-x", "fd::3", "a-b::c"]:
            why = a.fails("init", remote=bad)
            check(w.program == RUST or why == f"Not a remote address: {bad}", why)
        for fine in ["user@[::1]:x::y", "me@host::x", "ssh://[::1]/x", "/tmp/a::b"]:
            check("Not a remote address" not in a.fails("init", remote=fine), f"{fine} was refused")


def users_git_settings(base):
    hooks = base / "hooks"
    hooks.mkdir()
    for hook in "pre-commit", "commit-msg", "pre-push", "pre-rebase", "post-checkout":
        (hooks / hook).write_text(f"#!/bin/sh\ntouch {base}/ran-hook\nexit 1\n")
        (hooks / hook).chmod(0o755)
    template = base / "template/hooks"
    shutil.copytree(hooks, template)
    (base / "attributes").write_text("* text=auto eol=crlf\n")
    signing = "[gpg]\nprogram = /nowhere\n"
    cases = {
        "signing": f"{signing}[commit]\ngpgSign = true\n", "hooks": f"[core]\nhooksPath = {hooks}\n",
        "template": f"[init]\ntemplateDir = {template.parent}\n", "sha256": "[init]\ndefaultObjectFormat = sha256\n",
        "crlf": f"[core]\nautocrlf = true\nattributesFile = {base}/attributes\n", "untracked": "[status]\nshowUntrackedFiles = no\n",
        "others": "[pull]\nrebase = false\nff = only\n[push]\ndefault = nothing\n[fetch]\nprune = false\n[rebase]\nautoStash = true\n[merge]\nff = false\n",
    }
    refused = []
    for name, settings in cases.items():
        for w in worlds(base / name):
            a = w.first(ME + settings)
            a.write("notes.txt", "one\ntwo\n")
            results = [a.run("init")]
            if not failed(results[0]):
                b = w.machine("b", ME, joined=True)
                b.write("themes/b.json", {"b": 1})
                b.write("notes.txt", "one\ntwo\nthree\n")
                b.ok("sync")
                a.write("themes/a.json", "{\n}\n")
                results += [a.run("status"), a.run("sync")]
            if w.program == RUST:
                if any(failed(r) for r in results) or a.read("notes.txt") != b.read("notes.txt") or results[1]["dirty_count"] == 0:
                    refused.append(name)
                (base / "ran-hook").unlink(missing_ok=True)
                continue
            check(not any(failed(r) for r in results), f"{name}: {results}")
            check(results[1]["dirty_count"] == 1, f"{name}: {results[1]}")
            check(a.read("notes.txt") == b.read("notes.txt") == w.show("notes.txt"), f"{name}: line ends changed")
            check(set(w.names()) == set(a.files()), f"{name}: {w.names()}")
            check(not (base / "ran-hook").exists(), f"{name}: a hook ran")
    print(f"  user settings that break the Rust version: {', '.join(refused)}")
    check({"signing", "hooks", "crlf", "untracked"} <= set(refused), f"the Rust version now copes with more than {refused}")


def private_files(base):
    for w in worlds(base):
        a, b = w.two()
        for m in a, b:
            for name in m.files():
                (m.root / name).chmod(0o600)
        b.write(SNIPPETS, items("one", "two", "three", "secret"))
        b.write("workspaces/new/snippets.json", items("new"))
        b.ok("sync")
        a.ok("pull")
        modes = {name: (a.root / name).stat().st_mode & 0o777 for name in a.files()}
        wide = [name for name, mode in modes.items() if mode != 0o600]
        check(bool(wide) == (w.program == RUST), f"{w.program}: {modes}")
        if w.program == BLOOD:
            check((a.root / "workspaces/new").stat().st_mode & 0o777 == 0o700, "a new folder can be read by others")
            check(a.repo.stat().st_mode & 0o777 == 0o700, "the repository can be read by others")


def ignored_file_in_the_way(base):
    for w in worlds(base):
        a, b = w.two()
        (b.home / "ignore").write_text("themes/\n")
        b.settings(f"{ME}[core]\nexcludesFile = {b.home}/ignore\n")
        b.write("themes/x.json", {"b": 1})
        b.write(LINKS, items("b"))
        a.write("themes/x.json", {"a": 1})
        a.write("themes/y.json", {"a": 1})
        a.ok("sync")
        b.ok("sync") if w.program == RUST else b.fails("sync", "git ignores it")
        check(b.load("themes/x.json") == ({"a": 1} if w.program == RUST else {"b": 1}), "the wrong side won")
        check((b.root / "themes/y.json").exists() == (w.program == RUST), "a refused sync changed files")


def damaged_backup(base):
    for w in worlds(base):
        a, b = w.two()
        b.write("config.json", "<<<<<<< HEAD\n{}\n=======\n{}\n>>>>>>> x\n")
        b.write("themes/b.json", {})
        b.ok("sync")
        before = a.files()
        if w.program == RUST:
            a.ok("sync")
            check("<<<<" in a.read("config.json"), "the Rust version now looks at what it takes in")
        else:
            a.fails("sync", "config.json is damaged")
            check(a.files() == before, "a refused sync changed files")
            a.ok("force")


def lookalike_files(base):
    for w in worlds(base):
        a = w.first()
        a.write("themes/gone.json", {"x": 1})
        a.ok("init")
        b = w.machine("b", joined=True)
        for m in a, b:
            (m.root / "themes/gone.json").unlink()
            m.write(f"themes/{m.name}.json", {"x": 1})
        a.ok("sync")
        b.fails("sync", "Pull/rebase failed") if w.program == RUST else b.ok("sync")
        check(w.program == RUST or {"themes/a.json", "themes/b.json"} <= set(w.names()), f"{w.names()}")


def unfinished_rebase(base):
    a, b = worlds(base)[1].two()
    b.write(LINKS, items("b"))
    b.ok("sync")
    a.write(LINKS, items("a"))
    a.git("add", ".")
    a.git("commit", "-qm", "a")
    a.git("pull", "-q", "--rebase", "origin", "main", strict=False)
    before = a.read(LINKS)
    check("<<<<<<<" in before, "no conflict")
    for op in "sync", "pull", "force", "init":
        a.fails(op, "unfinished" if op != "init" else "Remote already")
    check(a.read(LINKS) == before, "changed")


SHIM = """#!/bin/sh
n=$(($(cat "$SHIM_COUNT") + 1))
echo $n > "$SHIM_COUNT"
if [ $n = "$SHIM_AT" ] && [ $SHIM_WHEN = before ]; then kill -9 $PPID; exit 1; fi
"$SHIM_GIT" "$@"
code=$?
if [ $n = "$SHIM_AT" ]; then kill -9 $PPID; fi
exit $code
"""


def shim(base):
    folder = base / "shim"
    folder.mkdir()
    (folder / "git").write_text(SHIM)
    (folder / "git").chmod(0o755)
    return folder


def killed_run(m, folder, op, at, when):
    count = m.home / "count"
    count.write_text("0")
    how = {"PATH": f"{folder}:{os.environ['PATH']}", "SHIM_COUNT": str(count), "SHIM_AT": str(at), "SHIM_WHEN": when, "SHIM_GIT": GIT}
    child = m.start(op, env=how)
    end(child, op)
    return child.returncode == -signal.SIGKILL


def a_minute_later(m):
    # A git that outlived the killed app is done by now.
    time.sleep(0.05)
    for lock in m.repo.rglob("*.lock"):
        os.utime(lock, (time.time() - 100,) * 2)


def killed_in_conflict(base):
    ours = worlds(base)[1]
    a, b = World(base / "rust-only", RUST).two()
    folder = shim(base)
    (folder / "git").write_text('#!/bin/sh\ncase "$*" in *"rebase --abort"*) kill -9 $PPID; exit 1 ;; esac\nexec "$SHIM_GIT" "$@"\n')
    b.write("config.json", {"b": 1})
    b.ok("sync")
    a.write("config.json", {"a": 1})
    child = a.start("sync", env={"PATH": f"{folder}:{os.environ['PATH']}", "SHIM_GIT": GIT})
    end(child, "sync")
    check(child.returncode == -signal.SIGKILL and "<<<<<<<" in a.read("config.json"), "the Rust version no longer leaves conflict markers")
    a.write("themes/after.json", {})
    a.fails("sync")
    check(not (a.root / "themes/after.json").exists(), "the Rust version no longer deletes what was saved after a crash")

    (folder / "git").write_text(SHIM)
    a, b = ours.two()
    b.write("config.json", {"b": 1})
    b.ok("sync")
    a.write("config.json", {"a": 1})
    before = a.files()
    at, points = 1, 0
    while killed_run(a, folder, "sync", at, "after"):
        check(a.files() == before, f"killed after git {at}: files changed")
        a_minute_later(a)
        at, points = at + 1, points + 1
    check(points > 10, f"only {points} places to stop at")
    a.fails("sync", "Pull/rebase failed")
    a.tidy()
    check(a.files() == before, "a conflict changed files")


def killed_anywhere(when, first, base):
    folder = shim(base)
    for at in range(first, 100, 4):
        w = World(base / f"{when}-{at}", BLOOD)
        a = w.first()
        a.write("themes/gone.json", {})
        a.ok("init")
        b = w.machine("b", joined=True)
        shutil.rmtree(b.root / "themes")
        b.write("config.json", b.load("config.json") | {"a": 100})
        b.write("workspaces/w/snippets.json", items("b"))
        b.write("themes/old.json", {})
        b.ok("sync")
        a.write(SNIPPETS, items("one", "two", "three", "mine"))
        if not killed_run(a, folder, "sync", at, when):
            break
        a.sound()
        check("text of mine" in a.read(SNIPPETS), f"killed {when} git {at}: a snippet is gone")
        a.write("themes/after.json", {})
        a_minute_later(a)
        a.ok("sync")
        a.tidy()
        check(a.load("config.json")["a"] == 100 and a.load("workspaces/w/snippets.json") == items("b"), f"killed {when} git {at}: b's changes are gone")
        check({n: d.decode() for n, d in a.files().items()} == {n: w.show(n) for n in w.names()}, f"killed {when} git {at}: not all backed up")
        themes = {name for name in w.names() if name.startswith("themes/")}
        check(themes == {"themes/after.json", "themes/old.json"}, f"killed {when} git {at}: {themes}")
        check(a.ok("status")["dirty_count"] == 0, "not clean")
        shutil.rmtree(w.base)
    check(at > 12, f"only {at} places to stop at")


def killed_while_placing(seed, base):
    r = random.Random(seed)
    a, b = World(base / "w", BLOOD).two()
    first = a.root / "workspaces/w0/snippets.json"

    def push(n):
        for i in range(60):
            b.write(f"workspaces/w{i}/snippets.json", items(f"{n}", *"abcdefgh") * 20)
        b.ok("sync")

    def placed(n):
        return sum(a.load(f"workspaces/w{i}/snippets.json")[0]["id"] == f"{n}" for i in range(60))

    def is_new(before):
        # Looked at without a pause: at no moment may the file be missing or empty.
        now = first.stat()
        check(now.st_size, "an empty file")
        return now.st_ino != before

    push(0)
    a.ok("sync")
    cut = 0
    for n in range(1, 7):
        push(n)
        a.write("themes/mine.json", {"n": n})
        before = first.stat().st_ino
        child = a.start("sync")
        wait_until(lambda: is_new(before) or child.poll() is not None, "file was placed", 0)
        time.sleep(r.random() * 0.03)
        child.kill()
        end(child, "sync")
        a.sound()
        cut += 0 < placed(n) < 60
        a_minute_later(a)
        a.ok("sync")
        a.tidy()
        check(placed(n) == 60 and a.load("themes/mine.json") == {"n": n}, "lost")
        b.ok("sync")
        check(a.files() == b.files(), "the machines differ")
    check(cut, "no run was killed between two files")


def killed_setup(when, base):
    theirs = World(base / "rust", RUST).first()
    theirs.repo.mkdir()
    theirs.fails("init", "not a git repository")
    folder = shim(base)
    for at in range(1, 100):
        w = World(base / f"{when}-{at}", BLOOD)
        a = w.first()
        if not killed_run(a, folder, "init", at, when):
            break
        a_minute_later(a)
        if failed(a.run("init")):
            check(w.names(), f"killed {when} git {at}: setup is stuck")
        a.ok("sync")
        check(set(w.names()) == set(a.files()), f"killed {when} git {at}: {w.names()}")
    check(at > 8, f"only {at} places to stop at")
    w = World(base / "half", BLOOD)
    a = w.first()
    a.repo.mkdir()
    check(a.ok("status")["initialized"] is False, "an empty folder counts as set up")
    a.ok("init")


def leftover_locks(base):
    for w in worlds(base):
        a = w.first()
        a.ok("init")
        a.write(LINKS, items("a"))
        locks = [a.repo / name for name in ["index.lock", "HEAD.lock", "refs/heads/main.lock", "refs/remotes/origin/main.lock"]]
        for lock in locks:
            lock.write_text("")
        a.fails("sync", "index.lock")
        a_minute_later(a)
        if w.program == RUST:
            a.fails("sync", "index.lock")
        else:
            a.ok("sync")
            a.tidy()


def clock_was_wrong(base):
    for w in worlds(base):
        a = w.first()
        a.ok("init")
        a.write(LINKS, items("a"))
        check(a.ok("due", last_synced_ms=int(time.time() * 1000) + 10**9) == (w.program == BLOOD), f"{w.program}")


def slow_remote(m, seconds):
    script = m.world.base / "slow"
    script.write_text(f'#!/bin/sh\necho started >> "{m.world.base}/slow-started"\nsleep {seconds} &\necho $! > "{m.world.base}/slow-child"\nwait\nexec "$@"\n')
    script.chmod(0o755)
    m.git("config", "remote.origin.uploadpack", f"{script} git-upload-pack")


def wait_until(ready, what, pause=0.01):
    last = time.monotonic() + 100
    while not ready():
        check(time.monotonic() < last, f"no {what}")
        time.sleep(pause)


def saves_during_slow_network(base):
    a, _ = World(base / "w", BLOOD).two()
    slow_remote(a, 3)
    a.saving = True
    child = a.start("sync")
    wait_until((a.world.base / "slow-started").exists, "fetch started")
    started = time.monotonic()
    a.ok("churn", count=1)
    took = time.monotonic() - started
    check(child.poll() is None and took < 1.5, f"a save took {took:.1f}s while the network was slow")
    check(a.finish(child, "sync") is None, "sync failed")
    check(a.files().keys() == set(a.world.names()) | {"analytics.jsonl"}, f"{a.world.names()}")
    check("mine 0" in a.world.show(SNIPPETS), "what was saved during the fetch waits for the next sync")


def hanging_network(base):
    a, _ = World(base / "w", BLOOD).two()
    slow_remote(a, 70)
    a.write(LINKS, items("a"))
    started = time.monotonic()
    a.fails("sync", "timed out after 30s")
    took = time.monotonic() - started
    pid = int((a.world.base / "slow-child").read_text())
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    check(30 <= took < 33 and (not state or state.startswith("Z")), f"took {took:.1f}s and left {state!r}")
    a.git("config", "--unset", "remote.origin.uploadpack")
    a.ok("sync")
    a.tidy()


ROUNDS = 500


def saves_during_syncs(base):
    a, b = World(base / "w", BLOOD).two()
    a.config["include_analytics"] = b.config["include_analytics"] = True
    a.write("config.json", {"active_workspace": "p", "workspaces": [{"id": "p", "name": "P", "color": "c"}], "screenshot_dirs": []})
    # So that the store has written every setting once, and b's change is not next to them.
    a.ok("churn", count=1)
    a.ok("sync")
    b.ok("sync")
    a.saving = True
    saving = a.start("churn", count=ROUNDS)
    n = met = 0
    last = time.monotonic() + 300
    while saving.poll() is None:
        check(time.monotonic() < last, "the saves do not end")
        n += 1
        a.sound()
        snippets = b.load(SNIPPETS)
        snippets[0]["text"] = f"from b {n}"
        b.write(SNIPPETS, snippets)
        config = b.load("config.json")
        config["workspaces"][0]["color"] = f"from b {n}"
        b.write("config.json", config)
        b.ok("sync")
        a.ok("sync")
        met += a.load(SNIPPETS)[0]["text"] == a.load("config.json")["workspaces"][0]["color"] == f"from b {n}"
    check(a.finish(saving, "churn") is None, "a save failed")
    check(met == n >= 5, f"{met} of {n} changes from b arrived")
    a.ok("sync")
    b.ok("sync")
    saved = [0, *range(ROUNDS)]
    for m in a, b:
        m.sound()
        check([x["name"] for x in m.load(SNIPPETS)[3:]] == [f"mine {i}" for i in saved], f"{m.name}: {len(m.load(SNIPPETS)) - 3} of {ROUNDS + 1} snippets")
        check(m.load("config.json")["screenshot_dirs"] == [f"mine/{i}" for i in saved], f"{m.name}: settings were lost")
    check([x["text"] for x in a.load("clipboard.json")] == [f"{MARK} {i}" for i in range(ROUNDS - 1, ROUNDS - 201, -1)], "clipboard entries were lost")
    check([x["name"] for x in a.load(HIDDEN)[1:]] == [f"{MARK} {i}" for i in saved], "sensitive snippets were lost")
    check([x["name"] for x in b.load(HIDDEN)] == [f"{MARK} b"], "sensitive snippets travelled")
    check([json.loads(line)["ts"] for line in a.read(LOG).splitlines()] == saved and a.read(LOG) == b.read(LOG), "events were lost")


def what_is_pushed(base):
    private = [
        "lock", "backup_state.json", "clipboard.json", "recommender_state.json", "config.json.corrupt", "config.json.damaged-1", "clipboard.json.damaged-2", "workspaces/p/snippets.json.damaged-1",
        "workspaces/deleted/snippets.private.json", HIDDEN, "migration/report.json", "migration/kept/clipboard.json", "migration/kept/workspaces/p/snippets.json",
    ]
    backed_up = [
        "config.json", "recents.json", "zoom.json", "instance.lock", LINKS, "workspaces/deleted/quicklinks.json", "themes/x.json",
        "themes/clipboard.json", ".DS_Store",
    ]
    lists = [SNIPPETS, "workspaces/deleted/snippets.json"]
    never = ["apps_cache.json", "icons/x.png", "x.tmp", "clipboard.json.tmp", f"{HIDDEN}.tmp", "migration.1.2.tmp/data/clipboard.json"]
    for analytics in False, True:
        for w in worlds(base / str(analytics)):
            a = w.machine("a")
            for name in [*backed_up, "analytics.jsonl"]:
                a.write(name, "{}")
            for name in lists:
                a.write(name, "[]")
            for name in private + never:
                a.write(name, [secret(MARK)])
            a.ok("init", include_analytics=analytics)
            want = {".gitignore", *backed_up, *lists} | ({"analytics.jsonl"} if analytics else set()) | (set(private) if w.program == RUST else set())
            check(set(w.names()) == want, f"{w.program}: {set(w.names()) ^ want}")


def snippet(name, text=None, rev=1, **more):
    return items(name)[0] | {"text": text or f"text of {name}", "rev": rev} | more


def secret(name, **more):
    return snippet(name, f"{MARK} {name}", sensitive=True, **more)


def upgraded(m):
    """The same folder, opened by this version from now on."""
    m.program = BLOOD
    return m


LOG = "analytics.jsonl"


def event(kind, name, **more):
    # As the Rust version writes it: the name of a clipboard entry is its text.
    data = {"duration_ms": 1, "dwell_ms": 2, "error": None, "kind": kind, "kind_filter": None, "name": name, "outcome": "executed", "q": "typed", "result_count": 3, "success": True}
    return json.dumps({"ts": 1, "session_id": "s", "kind": "execute", "data": data | more}, ensure_ascii=False, separators=(",", ":")) + "\n"


def old_backup(w):
    # As the Rust version leaves it: everything in one list, and all of it on the remote.
    a = w.machine("a")
    a.program = RUST
    store_files(a)
    a.write(SNIPPETS, [snippet("one"), secret("s1"), snippet("two"), secret("s2", deleted=True), snippet("three")])
    a.write("clipboard.json", items(f"{MARK} clip"))
    a.write("recommender_state.json", {MARK: 1})
    a.write("lock", "")
    a.write(LOG, event("clipboard", f"{MARK} clip") + event("app", "Notes"))
    a.config["include_analytics"] = True
    a.ok("init")
    return a


def listed(m):
    return [(x["id"], x["text"]) for x in json.loads(m.ok("list"))]


def shared(w):
    return json.loads(w.show(SNIPPETS))


def is_private_only_here(a):
    w = a.world
    check(MARK not in w.show(SNIPPETS) and not [n for n in w.names() if PRIVATE.fullmatch(n)], f"still in the newest commit: {w.names()} {w.show(SNIPPETS)}")
    check(MARK not in w.show(LOG) and MARK not in a.read(LOG), "still in the usage log")
    check(MARK in a.read("clipboard.json") and not any(x.get("sensitive") for x in a.load(SNIPPETS)), "not separated")


def first_backup_after_upgrade(base):
    for op in "sync", "pull", "force":
        w = World(base / op, BLOOD)
        a = upgraded(old_backup(w))
        before, clip = [("one", "text of one"), ("s1", f"{MARK} s1"), ("two", "text of two"), ("three", "text of three")], a.read("clipboard.json")
        check(listed(a) == before, f"{listed(a)}")
        check(a.ok("status")["dirty_count"] == 0, "an upgrade alone counts as a change")
        a.ok(op)
        a.ok("sync")
        is_private_only_here(a)
        check(listed(a) == before and a.read("clipboard.json") == clip, f"{op}: {listed(a)}")
        check([x["id"] for x in a.load(HIDDEN)] == ["s1", "s2"] and [x["id"] for x in shared(w)] == ["one", "two", "three"], f"{a.load(HIDDEN)}")
        check(a.ok("status")["dirty_count"] == 0, "not clean")
        history = w.history().count("smallcast@local")
        a.ok("sync")
        check(w.history().count("smallcast@local") == history, "a second sync made a commit")


def old_app_changed_it_meanwhile(base):
    for op in "sync", "pull":
        w = World(base / op, BLOOD)
        a = old_backup(w)
        b = w.machine("b")
        b.program = RUST
        b.join()
        theirs = [snippet("one", "from b", rev=2), secret("s1"), snippet("two"), secret("s2", deleted=True), snippet("three"), secret("s3")]
        b.write(SNIPPETS, theirs)
        b.write("clipboard.json", items(f"{MARK} b", f"{MARK} clip"))
        b.write("recommender_state.json", {MARK: 2})
        b.config["include_analytics"] = True
        b.write(LOG, b.read(LOG) + event("clipboard", f"{MARK} from b") + event("app", "from b"))
        b.ok("sync")
        upgraded(a)
        a.write("clipboard.json", items(f"{MARK} a", f"{MARK} clip"))
        a.write("recommender_state.json", {MARK: 3})
        a.write("themes/a.json", {})
        a.ok(op)
        a.ok("sync")
        is_private_only_here(a)
        check(a.load("clipboard.json") == items(f"{MARK} a", f"{MARK} clip"), "the clipboard history changed")
        check(dict(listed(a)) == {"one": "from b", "s1": f"{MARK} s1", "two": "text of two", "three": "text of three", "s3": f"{MARK} s3"}, f"{listed(a)}")
        # Not ours to prevent: git takes a file away that another machine stopped tracking.
        b.ok("sync")
        check(not (b.root / "clipboard.json").exists() and MARK not in b.read(SNIPPETS), "the Rust version now keeps what left the backup")
        w.public.clear()
        b.write("clipboard.json", items(f"{MARK} b2"))
        b.write(SNIPPETS, b.load(SNIPPETS) + [secret("s4")])
        b.ok("sync")
        a.ok("sync")
        is_private_only_here(a)
        check("s4" in dict(listed(a)), "what the Rust version pushed is lost")
        check(a.read(LOG).count("Clipboard entry") == 2 and "from b" in a.read(LOG), a.read(LOG))


def old_app_left_commits_behind(base):
    for op in "sync", "force", "init":
        w = World(base / op, BLOOD)
        a = old_backup(w)
        w.remote.rename(w.base / "away")
        for n in range(2):
            a.write("clipboard.json", items(f"{MARK} later {n}"))
            a.write(SNIPPETS, [*a.load(SNIPPETS), snippet(f"n{n}"), secret(f"later{n}")])
            a.write(LOG, a.read(LOG) + event("clipboard", f"{MARK} later {n}"))
            a.fails("sync")
        (w.base / "away").rename(w.remote)
        upgraded(a)
        if op == "init":
            w.remote.rename(w.base / "old")
            git("init", "--quiet", "--bare", "--initial-branch=main", w.remote)
            w.public.clear()
        a.ok(op)
        a.ok("sync")
        is_private_only_here(a)
        check([x["id"] for x in shared(w)] == ["one", "two", "three", "n0", "n1"], f"{shared(w)}")
        w.public.clear() if op == "init" else None
        a.ok("sync", branch="other")
        check(len(listed(a)) == 8, f"{listed(a)}")


def never_seen_branch(base):
    w = World(base / "w", BLOOD)
    a = upgraded(old_backup(w))
    git("--git-dir", w.remote, "update-ref", "-d", "refs/heads/main")
    git("--git-dir", w.remote, "-c", "gc.reflogExpire=now", "gc", "--quiet", "--prune=now")
    w.public.clear()
    a.ok("sync")
    is_private_only_here(a)


def marked_later(base):
    for pushed in True, False:
        w = World(base / str(pushed), BLOOD)
        a = w.first()
        a.write(SNIPPETS, [snippet("one"), *([snippet("s", "marked later")] if pushed else []), snippet("two")])
        a.ok("init")
        if not pushed:
            # Committed while there was no remote to push to.
            w.remote.rename(w.base / "away")
            a.write(SNIPPETS, [snippet("one"), snippet("s", "marked later"), snippet("two")])
            a.fails("sync")
            (w.base / "away").rename(w.remote)
        w.seen()
        w.marks.append("marked later")
        a.ok("change", ask={"id": "s", "sensitive": True})
        a.write("themes/x.json", {})
        a.ok("sync")
        check([x["id"] for x in shared(w)] == ["one", "two"], f"{shared(w)}")
        check([x[0] for x in listed(a) if MARK not in x[0]] == ["one", "s", "two"], f"{listed(a)}")
        a.ok("delete", ask={"id": "s"})
        a.write("themes/x.json", {"x": 1})
        a.ok("sync")
        check([x["id"] for x in shared(w)] == ["one", "two"] and any(x["id"] == "s" and x["deleted"] for x in a.load(HIDDEN)), "the deletion marker")


def unmarked(base):
    w = World(base / "w", BLOOD)
    a = w.first()
    a.ok("init")
    a.write(HIDDEN, [snippet("s", f"{MARK} s", sensitive=True, placed_after="one")])
    a.ok("sync")
    a.ok("change", ask={"id": "s", "sensitive": False, "text": "for all"})
    a.ok("sync")
    check([(x["id"], x["text"]) for x in shared(w)][:2] == [("one", "text of one"), ("s", "for all")] and a.load(HIDDEN) == [], f"{shared(w)}")


def marked_here_changed_there(base):
    for rev, deleted, want in (2, False, "mine"), (3, False, "both"), (3, True, "kept"), (2, True, "mine"):
        for op in "sync", "pull":
            w = World(base / f"{rev}-{deleted}-{op}", BLOOD)
            a, b = w.two()
            b.write(SNIPPETS, [snippet("one"), snippet("two", "from b", rev=rev, deleted=deleted), snippet("three")])
            b.ok("sync")
            a.ok("change", ask={"id": "two", "sensitive": True, "text": f"{MARK} two"})
            check(next(x["rev"] for x in a.load(HIDDEN) if x["id"] == "two") == 2, "rev")
            a.ok(op)
            for _ in range(2):
                got = {i: t for i, t in listed(a) if i.startswith("two")}
                wanted = {"mine": {"two": f"{MARK} two"}, "both": {"two": "from b", "two-kept": f"{MARK} two"}, "kept": {"two-kept": f"{MARK} two"}}[want]
                check(got == wanted, f"rev {rev} {deleted}: {got}")
                a.ok("sync")
            check([x["id"] for x in shared(w)] == (["one", "three"] if want == "mine" else ["one", "two", "three"]), f"{shared(w)}")
            b.ok("sync")


def damaged_snippets(base):
    cases = {"shared": SNIPPETS, "private": HIDDEN}
    for name, file in cases.items():
        w = World(base / name, BLOOD)
        a = w.first()
        a.ok("init")
        a.write(file, f'[{{"id": "x", "text": "{MARK} cut off')
        a.write("themes/x.json", {})
        before, had = a.everything(), w.objects().keys()
        for op in "sync", "pull", "force":
            a.fails(op, f"{file} is damaged")
            check(a.everything() == before and w.objects().keys() == had, f"{op} changed something")
        a.write(file, [])
        a.ok("sync")
    w = World(base / "theirs", BLOOD)
    a, b = w.two()
    b.program = RUST
    b.write(SNIPPETS, "[<<<<<<<")
    b.ok("sync")
    a.write("themes/x.json", {})
    before = a.everything()
    a.fails("sync", "snippets.json is damaged")
    check(a.everything() == before, "changed")
    a.ok("force")


def old_usage_log(base):
    kept = event("app", "clipboard").encode() + b"\xff not UTF-8\n" + event("clipboard", "Clipboard entry").encode() + b'{"data": {"kind": "clipboard"}}\n' + event("command", "x", q="clipboard").replace(",", ", ").encode()
    lost = (event("clipboard", f"{MARK} text \u65e5\u672c") + event("clipboard", f"{MARK} failed", success=False, later=[1])).encode()
    cut = event("clipboard", f"{MARK} cut off")[:-90].encode()
    cleaned = (event("clipboard", "Clipboard entry") + event("clipboard", "Clipboard entry", success=False, later=[1])).encode()
    for op in "init", "sync", "force":
        w = World(base / op, BLOOD)
        a = w.first()
        a.config["include_analytics"] = True
        a.ok("init") if op != "init" else None
        (a.root / LOG).write_bytes(kept + lost + cut + b"\n" + kept + cut)
        a.ok(op)
        want = kept + cleaned + kept
        check((a.root / LOG).read_bytes() == want == git_bytes("--git-dir", w.remote, "show", f"main:{LOG}"), f"{op}: {(a.root / LOG).read_bytes()}")
        check(a.ok("status")["dirty_count"] == 0, "not clean")


def usage_log_in_unpushed_commits(base):
    # An earlier build of this version committed it as it was.
    for op in "sync", "pull", "force":
        w = World(base / op, BLOOD)
        a = w.first()
        a.config["include_analytics"] = True
        a.ok("init")
        a.write(LOG, event("clipboard", f"{MARK} text"))
        a.git("add", LOG)
        a.git("commit", "--quiet", "-m", "smallcast: backup")
        a.ok(op)
        a.ok("sync")
        check(w.show(LOG) == a.read(LOG) == event("clipboard", "Clipboard entry"), f"{op}: {a.read(LOG)}")


def big_usage_log(base):
    w = World(base / "w", BLOOD)
    a = upgraded(old_backup(w))
    a.write(LOG, event("clipboard", f"{MARK} big") * 80_000)
    a.ok("sync")
    is_private_only_here(a)
    check(a.read(LOG).count("Clipboard entry") == 80_000, "events were lost")


def usage_log_left_out_again(base):
    for op in "sync", "pull", "force", "init":
        for pushed in True, False:
            for meanwhile in False, True:
                # A force push is refused after another machine pushed.
                if op == "init" and (pushed or meanwhile) or op == "force" and meanwhile:
                    continue
                w = World(base / f"{op}-{pushed}-{meanwhile}", BLOOD)
                a = w.first()
                if pushed:
                    a.write(LOG, "one\n")
                a.ok("init", include_analytics=True)
                b = w.machine("b", joined=True)
                w.remote.rename(w.base / "away")
                for n in range(2):
                    a.write(LOG, f"one\n{MARK} {n}\n")
                    a.write("themes/a.json", {"n": n})
                    a.fails("sync", include_analytics=True)
                (w.base / "away").rename(w.remote)
                if op == "init":
                    w.remote.rename(w.base / "old")
                    git("init", "--quiet", "--bare", "--initial-branch=main", w.remote)
                if meanwhile:
                    b.write("themes/b.json", {})
                    b.ok("sync", include_analytics=pushed)
                a.ok(op)
                a.ok("sync")
                check((w.show(LOG) == "one\n") if pushed else (LOG not in w.names()), f"{op} {pushed}: {w.names()}")
                check(a.read(LOG) == f"one\n{MARK} 1\n" and w.show("themes/a.json") == a.read("themes/a.json"), "the log changed, or a theme is lost")
                check(a.ok("status")["dirty_count"] == a.ok("status")["ahead"] == 0, "not clean")
                commits = w.commits()
                a.ok("sync")
                check(w.commits() == commits, "a second sync made a commit")
                a.write(LOG, "one\nagain\n")
                a.ok("sync", include_analytics=True)
                check(w.show(LOG) == "one\nagain\n", "switched on again")


HOUR = 3_600_000


def settings_with_a_time(m, at, **more):
    # As the versions before this one left it: the time of the last backup among what is backed up.
    m.write("config.json", m.load("config.json") | {"backup": m.config | {"last_synced_ms": at, "last_error": None}} | more)


def has_no_time(settings):
    backup = json.loads(settings)["backup"]
    check(backup["last_synced_ms"] is None and backup["last_error"] is None, f"the last backup is in the settings: {settings}")


def nothing_to_do_after_a_backup(base):
    for before in None, 1000:
        w = World(base / str(before), BLOOD)
        a = w.first()
        # So that the store has written every setting once.
        a.ok("churn", count=1)
        settings_with_a_time(a, before)
        a.ok("init")
        now = 10 * HOUR
        for n in range(3):
            a.write("themes/x.json", {"n": n})
            now += HOUR
            check(a.ok("round", ask={"now": now}) is True, "a change was not backed up")
            check(a.load("backup_state.json") == {"last_synced_ms": now, "last_error": None}, a.read("backup_state.json"))
            status, commits = a.ok("status"), w.commits()
            check((status["dirty_count"], status["ahead"], status["behind"]) == (0, 0, 0), f"after a backup {status}")
            for _ in range(10):
                now += HOUR
                check(a.ok("round", ask={"now": now}) is False, "backed up without a change")
            check(w.commits() == commits, f"{w.commits() - commits} commits for nothing")
        has_no_time(w.show("config.json"))
        w.remote.rename(w.base / "away")
        a.write("themes/x.json", {})
        now += HOUR
        a.ok("round", ask={"now": now})
        (w.base / "away").rename(w.remote)
        check("does not appear" in a.load("backup_state.json")["last_error"], "the error")
        has_no_time(a.read("config.json"))
        a.ok("round", ask={"now": now})
        check(a.ok("status")["dirty_count"] == a.ok("status")["ahead"] == 0, "the error counts as a change")


def two_times_never_conflict(base):
    for other in BLOOD, RUST:
        w = World(base / Path(other).name, BLOOD)
        a = w.first()
        settings_with_a_time(a, 1000)
        a.program = RUST
        a.ok("init")
        b = w.machine("b", joined=True)
        b.program = other
        # Both wrote their own time, and one could not push it yet.
        settings_with_a_time(b, 3000)
        b.ok("sync")
        w.remote.rename(w.base / "away")
        settings_with_a_time(a, 2000)
        a.fails("sync")
        (w.base / "away").rename(w.remote)
        w.seen()
        upgraded(a)
        now = 10 * HOUR
        for n in range(5):
            for m in b, a:
                now += HOUR
                if m.program == RUST:
                    # The Rust version still conflicts with whoever changed the settings since its last sync, so it asks first.
                    m.ok("sync")
                m.write(f"themes/{m.name}.json", {"n": n})
                if m.program == BLOOD:
                    check(m.ok("round", ask={"now": now}) is True and m.load("backup_state.json")["last_error"] is None, m.read("backup_state.json"))
                else:
                    settings_with_a_time(m, now)
                    m.ok("sync")
        b.ok("sync")
        check(a.load("themes/b.json") == b.load("themes/a.json") == {"n": 4}, "the machines did not meet")
        a.ok("sync")
        has_no_time(w.show("config.json"))


def killed_after_upgrade(when, first, base):
    folder = shim(base)
    w = World(base / "start", BLOOD)
    a = old_backup(w)
    b = w.machine("b")
    b.program = RUST
    b.join()
    b.write(SNIPPETS, [*b.load(SNIPPETS), secret("s3"), snippet("four")])
    b.write("clipboard.json", items(f"{MARK} b"))
    b.ok("sync")
    w.remote.rename(w.base / "away")
    a.write("clipboard.json", items(f"{MARK} a"))
    a.fails("sync")
    (w.base / "away").rename(w.remote)
    upgraded(a)
    for at in range(first, 200, 4):
        m = a.copied(base / f"{when}-{at}")
        m.before = m.own()
        if not killed_run(m, folder, "sync", at, when):
            break
        m.kept("killed sync")
        m.world.leaks("a killed sync")
        m.sound()
        a_minute_later(m)
        m.ok("sync")
        m.tidy()
        is_private_only_here(m)
        ids = [x for x, _ in listed(m)]
        check(sorted(ids) == ["four", "one", "s1", "s3", "three", "two"], f"killed {when} git {at}: {ids}")
        shutil.rmtree(m.world.base)
    check(at > 40, f"only {at} places to stop at")


def mixed(seed, base):
    # Two machines with this version and one with the Rust version on one remote, and private things everywhere.
    r = random.Random(seed)
    w = World(base / "w", BLOOD)
    a = upgraded(old_backup(w))
    b, old = w.machine("b", joined=True), w.machine("old")
    old.program = RUST
    old.join()
    refused = 0
    for n in range(14):
        m = r.choice([a, a, b, b, old])
        for _ in range(r.randint(0, 3)):
            path = m.root / SNIPPETS
            snippets = m.load(SNIPPETS) if path.exists() else []
            kind = r.choice(["plain", "secret", "clip", "mark", "delete", "change", "theme", "log"])
            ids = [x["id"] for x in (snippets if m is old else json.loads(m.ok("list")))]
            if kind in ("plain", "secret"):
                snippets.insert(r.randint(0, len(snippets)), (secret if kind == "secret" else snippet)(f"{m.name}{n}{r.randint(0, 999)}"))
                m.write(SNIPPETS, snippets)
            elif kind == "clip":
                m.write("clipboard.json", items(f"{MARK} {m.name} {n}"))
            elif kind == "theme":
                m.write(f"themes/{m.name}.json", {"n": n})
            elif kind == "log":
                m.write(LOG, (m.read(LOG) if (m.root / LOG).exists() else "") + event("clipboard", f"{MARK} {m.name} {n}"))
            elif m is not old and ids:
                x = r.choice(ids)
                m.ok("delete", ask={"id": x}) if kind == "delete" else m.ok("change", ask={"id": x, "text": f"{MARK} {n}", "sensitive": True})
        op = r.choice(["sync", "sync", "sync", "pull", "force"])
        if m is not old and r.random() < 0.2:
            m.config["include_analytics"] = not m.config["include_analytics"]
        result = m.run(op)
        if failed(result):
            refused += 1
            check(any(why in result["error"] for why in ["Pull/rebase failed", "Pull failed", "Another machine", "stale info"]), f"{m.name} {op}: {result}")
            if m is not old or r.random() < 0.5:
                m.run("force")
        m.sound() if m is not old else None
    return refused


def file_watcher(base):
    # Git's watcher never answers for a repository that is inside the folder and not called `.git`, and git waits for it without a limit.
    for w in worlds(base):
        a = w.first(f"{ME}[core]\nfsmonitor = true\n")
        trace = w.base / "trace"
        trace.mkdir()
        how = {"env": {"GIT_TRACE2_EVENT": str(trace)}}
        if w.program == RUST:
            try:
                a.finish(a.start("init", **how), "init", 5)
                raise Mismatch("the Rust version no longer hangs")
            except Hung:
                pass
        else:
            a.ok("init", **how)
            b = w.machine("b", joined=True)
            for op in "sync", "pull", "force":
                b.write("themes/b.json", {"before": op})
                b.ok("sync")
                a.write("themes/a.json", {"before": op})
                a.ok("status", **how)
                a.ok("sync", **how) if op == "force" else None
                a.ok(op, **how)
            b.write("config.json", {"b": 1})
            b.ok("sync")
            a.write("config.json", {"a": 1})
            a.fails("sync", "Pull/rebase failed", **how)
        calls = [f.read_text() for f in trace.iterdir()]
        check(any("fsmonitor--daemon" in c for c in calls) == (w.program == RUST), f"{w.program}: {len(calls)} git calls")
        check(len(calls) > 50 or w.program == RUST, f"only {len(calls)} git calls seen")


def names_one_to_the_disk(base):
    for w in worlds(base):
        a, b = w.two()
        b.write("themes/dark.json", {"b": 1})
        b.ok("sync")
        a.write("themes/Dark.json", {"a": 1})
        before = a.files()
        a.ok("sync") if w.program == RUST else a.fails("sync", "names that are the same to this disk (themes/")
        check(a.files() == before, "a file was replaced")
        (a.root / "themes/Dark.json").rename(a.root / "themes/mine.json")
        a.ok("sync")
        check(("themes/dark.json" in w.names()) == (w.program == BLOOD), f"{w.program}: {w.names()}")
        if w.program == RUST:
            continue
        check(a.load("themes/dark.json") == {"b": 1} and a.load("themes/mine.json") == {"a": 1}, "the wrong text")

        # Renamed in two steps, so that git sees it.
        b.ok("sync")
        (b.root / "themes/dark.json").unlink()
        b.ok("sync")
        b.write("themes/DARK.json", {"b": 2})
        b.ok("sync")
        a.ok("sync")
        check(a.load("themes/dark.json") == {"b": 2} and a.ok("status")["dirty_count"] == 0, "a renamed file did not arrive")

        w.plant(**{"themes/\u00e9.json": '"one"', "themes/e\u0301.json": '"two"'})
        before = a.files()
        a.fails("sync", "names that are the same to this disk (themes/")
        check(a.files() == before, "a refused sync changed files")


def edited_during_sync(base):
    a, b = worlds(base)[1].two()
    b.write("themes/x.json", {})
    b.ok("sync")
    a.ok("sync")
    b.write("themes/x.json", {"b": 1})
    b.ok("sync")
    folder = shim(base)
    (folder / "git").write_text(f'#!/bin/sh\ncase "$*" in *"worktree add"*) echo typed > "{a.root}/themes/x.json" ;; esac\nexec "{GIT}" "$@"\n')
    a.fails("sync", "changed a file during the sync", env={"PATH": f"{folder}:{os.environ['PATH']}"})
    check(a.read("themes/x.json") == "typed\n", "an edit was lost")
    a.fails("sync", "Pull/rebase failed")
    check(a.read("themes/x.json") == "typed\n", "an edit was lost")


def file_becomes_folder(base):
    for w in worlds(base):
        a, b = w.two()
        b.write("x", "file")
        b.write("y/file", "in y")
        b.ok("sync")
        a.ok("sync")
        (b.root / "x").unlink()
        shutil.rmtree(b.root / "y")
        b.write("x/file", "in x")
        b.write("y", "file")
        b.ok("sync")
        a.ok("sync")
        check(a.files() == b.files() and a.read("x/file") == "in x", f"{w.program}: {a.files()}")


CASES = [
    hanging_network, saves_during_syncs, users_git_settings, killed_in_conflict, advice_after_full_remote, overwritten_remote, put_back_to_an_older_one, overwritten_then_put_back,
    force_push_with_changes, force_push_is_leased, pull_with_changes, lookalike_files, analytics_turned_off, private_log_kept, no_identity, branch_changed,
    branch_names, branch_vanished, remote_vanished, remote_runs_program, private_files, ignored_file_in_the_way, damaged_backup, unfinished_rebase, leftover_locks,
    clock_was_wrong, saves_during_slow_network, what_is_pushed, edited_during_sync, file_becomes_folder, first_backup_after_upgrade, old_app_changed_it_meanwhile,
    old_app_left_commits_behind, never_seen_branch, marked_later, unmarked, marked_here_changed_there, damaged_snippets,
    old_usage_log, usage_log_in_unpushed_commits, big_usage_log, usage_log_left_out_again,
    nothing_to_do_after_a_backup, two_times_never_conflict,
]
if MAC:
    CASES += [file_watcher, names_one_to_the_disk]
SPECIAL = {f"killed_while_placing-{seed}": partial(killed_while_placing, seed) for seed in range(4)}
SPECIAL |= {f"killed_anywhere-{when}-{first}": partial(killed_anywhere, when, first) for when in ("before", "after") for first in range(1, 5)}
SPECIAL |= {f"killed_after_upgrade-{when}-{first}": partial(killed_after_upgrade, when, first) for when in ("before", "after") for first in range(1, 5)}
SPECIAL |= {f"mixed-{seed}": partial(mixed, seed) for seed in range(60)}
SPECIAL |= {f"killed_setup-{when}": partial(killed_setup, when) for when in ("before", "after")}
SPECIAL |= {case.__name__: case for case in CASES}
ONLY = sys.argv[4] if len(sys.argv) > 4 else ""
SPECIAL = {name: case for name, case in SPECIAL.items() if re.match(ONLY, name)}


def special(name):
    base = WORK / name
    base.mkdir()
    return guarded(name, base, lambda: SPECIAL[name](base))


with ThreadPoolExecutor(JOBS) as pool:
    failures, wrong = pool.map(special, SPECIAL), pool.map(sequence, range(SEEDS))
    failures, wrong = [f for f in failures if f], [f for f in wrong if f]
print(f"sequences: {SEEDS}, results, data folders and remote history compared after every step; mismatches: {len(wrong)}")
print(f"special cases: {len(SPECIAL)}, failed: {len(failures)}")
for f in (failures + wrong)[:10]:
    print(f[:3000])
if failures or wrong:
    print(f"kept: {WORK}")
    sys.exit(1)
shutil.rmtree(WORK)
