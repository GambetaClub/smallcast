import json
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit(f"parity.py needs Python 3.10 or newer, not {sys.version.split()[0]}")

SEEDS = int(sys.argv[4]) if len(sys.argv) > 4 else 2400
# The path of a socket has room for 103 bytes, and the usual temporary folder takes half of them.
WORK = Path(tempfile.mkdtemp(prefix="parity-", dir="/tmp")).resolve()
BLOOD, RUST, STANDIN = (shutil.copy(program, WORK / name) for program, name in zip(sys.argv[1:4], ["blood", "rust", "standin"]))
HERE = Path(__file__).resolve().parent
PROGRAMS = ["pmset", "defaults", "open", "osascript"]
# Programs are also looked for here, so nothing real in them may be found.
OUTSIDE = [Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
GRACE = 1.5


class Mismatch(Exception):
    pass


def check(ok, what):
    if not ok:
        raise Mismatch(what)


def only_standins_can_run():
    rust = HERE.parents[3] / "desktop/src-tauri/src"
    for name in ["actions", "files", "system"]:
        source = (rust / f"{name}.rs").read_text().split("#[cfg(test)]")[0]
        for started in re.findall(r"Command::new\((.*)", source):
            known = [f'"{p}")' for p in PROGRAMS + ["pbcopy"]] + ['dirs::home_dir()?.join(".local/bin/fsearch"))', "cmd);"]
            check(any(started.startswith(k) for k in known), f"{name}.rs starts {started}")
    sources = "".join(p.read_text() for p in HERE.parent.glob("[a-z]*.blood"))
    check(sources.count("std.sys.command(") == 1 and sources.count("std.sys.spawn_io(") == 1, "more than one place starts programs")
    check(not re.search(r"\b(ask|output_of)\(\"[^\"]*/", sources), "a program is started by its path")
    check(not re.search(r"program: \"[^\"]*/", sources), "an action names its program by its path")


def jail(argv):
    # A second lock on macOS: the kernel refuses to start anything outside the work folder.
    if sys.platform != "darwin":
        real = [str(folder / p) for folder in OUTSIDE for p in PROGRAMS if (folder / p).exists()]
        check(not real, f"nothing here keeps the tests from starting {real}")
        return argv
    hidden = "".join(f'(deny file-read* (subpath "{folder}"))' for folder in OUTSIDE)
    profile = f'(version 1)(allow default)(deny process-exec*)(allow process-exec* (subpath "{WORK}")){hidden}'
    return ["/usr/bin/sandbox-exec", "-p", profile, *argv]


class Scene:
    def __init__(self, name):
        self.root = WORK / name
        self.home = self.root / "home"
        self.bin = self.root / "bin"
        self.home.mkdir(parents=True)
        self.bin.mkdir()
        for p in PROGRAMS:
            (self.bin / p).symlink_to(STANDIN)
        self.fsearch = self.home / ".local/bin/fsearch"
        self.fsearch.parent.mkdir(parents=True)
        self.fsearch.symlink_to(STANDIN)
        self.replies = {}

    def body(self, data):
        path = self.root / f"body-{len(list(self.root.iterdir()))}"
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        return str(path)

    def reply(self, call, out=None, err=None, **how):
        self.replies["\x1f".join(call)] = how | ({} if out is None else {"out": self.body(out)}) | ({} if err is None else {"err": self.body(err)})

    def drop(self, program):
        (self.fsearch if program == "fsearch" else self.bin / program).unlink()

    def run(self, program, op, limit=40, **path):
        (self.root / "replies.json").write_text(json.dumps(self.replies))
        log = self.root / "log"
        log.unlink(missing_ok=True)
        env = {"PATH": path.get("path", str(self.bin)), "HOME": str(self.home), "STANDIN_SCENE": str(self.root)}
        env = {name: value for name, value in env.items() if value is not None}
        started = time.monotonic()
        child = subprocess.Popen(
            jail([program, json.dumps(op)]), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True,
        )
        try:
            out, err = child.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.communicate()
            out = None
        self.took = time.monotonic() - started
        lines = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        self.calls = [line for line in lines if "call" in line]
        self.pids = [line.get("pid") or line["child"] for line in lines]
        check(all(c["stdin_is_null"] for c in self.calls), f"{op}: a program could read our input")
        if out is None:
            return "hung"
        check(child.returncode == 0, f"{Path(program).name} {op} exited {child.returncode}: {err.decode()}")
        return json.loads(out)

    def alive(self):
        return [p for p in self.pids if running(p)]

    def both(self, op):
        want = self.run(RUST, op)
        want_calls = self.calls
        got = self.run(BLOOD, op)
        return want, want_calls, got, self.calls

    def same(self, op):
        want, want_calls, got, got_calls = self.both(op)
        compare(op, want, want_calls, got, got_calls)
        return want


def running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")


def compare(op, want, want_calls, got, got_calls):
    if isinstance(want, dict) and "error" in want:
        want = {"error": bool(want["error"])}
        got = got | {"error": bool(got["error"])} if isinstance(got, dict) and "error" in got else got
    check(want == got, f"{op}\n  want {json.dumps(want, ensure_ascii=False)}\n  got  {json.dumps(got, ensure_ascii=False)}")
    a, b = ([json.dumps(c) for c in calls] for calls in ([c["call"] for c in want_calls], [c["call"] for c in got_calls]))
    if op["op"] in ("files", "screenshots"):
        a, b = sorted(a), sorted(b)
    check(a == b, f"{op}\n  Rust ran {a}\n  ours ran {b}")


ODD = ["alpha", "Beta", "déjà", "日本", "😀", "e\u0301", '"', "'", "\\", " ", "  ", "$x", "`id`", ";", "&&", "%s", "{tty}", "{cmd}", "\u00a0", "-n", "#", "é"]


def odd(r, most=4):
    return "".join(r.choice(ODD) for _ in range(r.randint(1, most)))


def folder(r):
    return "/" + "/".join(["Users", "someone"] + [odd(r).replace("/", "") for _ in range(r.randint(0, 3))])


def some(r, chance, yes, no=""):
    return yes if r.random() < chance else no


def mishap(r):
    return r.choice([{}] * 12 + [{"code": 1}, {"code": "signal"}, {"noise": 300_000}, {"noise": 300_000, "code": 3}])


NAMES = ["Report", "falko", "Fallback", "photo é", "ÉTÉ", "日本", 'say "hi"', "Q3 plan", "notes", "IMG_0001", "Makefile"]
EXTS = [".png", ".PNG", ".jpg", ".pdf", ".tar.gz", ".mov", ".heic", "."]
TREES = ["Desktop", "Documents", "Downloads", "Pictures", "Movies", "Library/Mobile Documents/com~apple~CloudDocs", "Library/CloudStorage/Drive", "Screenshots", "Shots é"]
NOISY = ["Library/Caches", "code/node_modules/x", "code/target", ".hidden", "Photos.photoslibrary/originals", "code/worktrees/a", "Some.app/Contents"]


def make_files(r, s, dotted, folders):
    made = {}
    for tree in r.sample(TREES, r.randint(2, 7)) + r.sample(NOISY, 2):
        top = s.home / tree
        top.mkdir(parents=True, exist_ok=True)
        paths = []
        for n in range(r.randint(0, 14)):
            stem = f"{r.choice(NAMES)}{r.choice(['', ' ', str(n)])}_{n}"
            path = top / some(r, 0.3, "sub/build" if r.random() < 0.3 else "Sub Folder") / (stem + (r.choice(EXTS) if dotted or r.random() < 0.7 else ""))
            path.parent.mkdir(parents=True, exist_ok=True)
            if r.random() < 0.05:
                path.symlink_to(r.choice([WORK / "nowhere", BLOOD, s.home]))
            elif folders and r.random() < 0.7:
                path.mkdir()
            else:
                path.write_bytes(b"x" * r.randint(0, 50))
                stamp = r.choice([r.randint(0, 2 * 10**18), r.randint(0, 2 * 10**18), -5 * 10**17, 1_700_000_000_123_456_789])
                os.utime(path, ns=(stamp, stamp))
            paths.append(str(path))
        made[str(top)] = paths + some(r, 0.2, [str(top / "gone.txt")], []) + some(r, 0.2, [str(top / ".DS_Store")], [])
    return made


def hits(r, paths):
    out = []
    for p in paths:
        hit = {"path": p, "score": r.choice([1, 0.5, 0.25, 12.75, r.random()]), "mtime": r.choice([5, 6, r.randint(0, 2**40)])}
        if r.random() < 0.04:
            hit |= r.choice([{"score": None}, {"mtime": -1}, {"score": "x"}, {"mtime": 1.5}, {"path": 5}, {"path": None}])
        out.append(hit)
    return r.choice([json.dumps({"hits": out, "took": 1}, ensure_ascii=r.random() < 0.5)] * 80 + ["", "{", "[]", '{"hits": 5}', '{"hits": [1, null, {}]}'])


def fsearch_replies(r, s, made, home_too):
    rules = []
    for root, paths in list(made.items()) + ([(str(s.home), sum(made.values(), []))] if home_too else []):
        grown = 0
        for window in ["1h", "6h", "1d", "7d", "30d", "365d"]:
            grown = r.randint(grown, len(paths))
            rules.append({"has": [f'in:"{root}"', f"mtime:<{window}"], "out": s.body(hits(r, paths[:grown]))} | some(r, 0.01, {"code": 1}, {}))
        rules.append({"has": [f'in:"{root}"'], "out": s.body(hits(r, paths))} | some(r, 0.1, mishap(r), {}))
    s.replies["fsearch"] = {"rules": rules}


def files(r, s):
    query = r.choice(["", "", " ", ".", "a", "o", "img", "falko", "FAL", "é", "ÉTÉ", "photo é", " report\u00a0", "^img$", "'plan'", "!notes", "ext:pdf q3", "zzz", '"hi"', "report !x a:b"])
    plain = query.strip() in ("", ".")
    folders = r.random() < 0.3
    # With nothing typed the Rust version drops names without a dot; `empty_query` covers that.
    made = make_files(r, s, plain, folders)
    roots = r.sample(sorted(made), r.randint(0, len(made)))
    fsearch_replies(r, s, made, True)
    s.same({
        "op": "files", "query": query, "newest": r.random() < 0.5, "folders": folders, "limit": r.choice([0, 1, 3, 20, 100]),
        "extensions": r.choice([[], [], ["PDF"], ["png", "x y"]]), "category": r.choice(["", "", "image", "screenshot"]),
        "roots": roots + some(r, 0.1, ["/nowhere"], []) + some(r, 0.1, [str(s.home / 'a"b')], []),
    })


def screenshots(r, s):
    made = make_files(r, s, True, False)
    fsearch_replies(r, s, made, False)
    place = r.choice(["~/Shots é", "~/Desktop", str(s.home / "Pictures"), "/nowhere", "~", "", " ~/Downloads "])
    s.reply(["defaults"], some(r, 0.8, place + "\n", ""), **some(r, 0.3, {"code": 1, "err": "does not exist\n"}, {}))
    dirs = r.sample(["~/Movies", "~/Documents", "/nowhere", "~nobody", ""], r.randint(0, 4))
    s.same({"op": "screenshots", "dirs": dirs})


BARE = ["lock", "sleep", "empty_trash", "restart", "shut_down", "log_out"]


def action(r, s):
    path = f"/Users/someone/{odd(r)}"
    op = r.choice([
        {"op": r.choice(["open_file", "reveal", "app"]), "path": path},
        {"op": "app", "path": f"/Applications/{odd(r)}.app"},
        {"op": "settings", "prefix": PREFIX, "pane": r.choice(PANES)},
        {"op": r.choice(BARE)},
    ])
    s.reply(["osascript"], **r.choice([{}, {}, {"code": 1}, {"code": "signal"}, {"noise": 200_000}]))
    s.reply(["pmset"], **r.choice([{}, {"code": 1}]))
    s.reply(["open"])
    s.same(op)
    ran = [c["call"] for c in s.calls]
    plan = s.run(BLOOD, op | {"plan": True})
    check(not s.calls, f"{op}: planning ran {s.calls}")
    found = plan[0].startswith("/") or (s.bin / plan[0]).exists()
    check(ran == ([plan] if found else []), f"{op}: planned {plan}, ran {ran}")


OLD_APP = HERE.parents[3] / "desktop"
PREFIX = re.search(r'id\.startsWith\("settings:"\).*?openUrl\(`([^$]*)\$\{id\.slice\("settings:"\.length\)\}`\)', (OLD_APP / "src/App.tsx").read_text(), re.S)[1]
PANES = re.findall(r'^    \("([^"]+)", ', (OLD_APP / "src-tauri/src/commands.rs").read_text().split("const SETTINGS_PANES")[1].split("];")[0], re.M)
ADDRESSES = [
    "https://example.com/?q={q}", "https://example.com/{q}/{name}", "mailto:{name}@example.com", "x-example://run?a={q}", "example.com", "{q}", "{name}{q}",
    "file:///tmp/{q}", "/Users/someone/{name}.txt", "~/Notes", "notes/{q}", "plain words {q}", "", " -a", "\u2013x", "{", "}", "{}", "}{q}{", "{q{name}}", "{ q }", "{q", "{é}",
]


def quicklink(r, s):
    answers = {k: r.choice([odd(r), "", "{q}", "{name}", "a b&c=d", "}", "-aCalculator"]) for k in r.sample(["q", "name", "", "é", " q ", "q{name"], r.randint(0, 6))}
    url = r.choice(ADDRESSES) + some(r, 0.4, r.choice(ADDRESSES))
    s.reply(["open"], **some(r, 0.2, {"noise": 200_000}, {}))
    op = {"op": "quicklink", "url": some(r, 0.05, "-") + url, "answers": answers, "browser": r.choice(["default", "chrome", "safari"])}
    want, want_calls, got, got_calls = s.both(op)
    if want_calls[0]["call"][-1].startswith("-"):
        check(want is None and got == {"error": "refused"} and not got_calls, f"{op}: not refused: {got} {got_calls}")
    else:
        compare(op, want, want_calls, got, got_calls)


KINDS = {quicklink: 5, files: 5, screenshots: 2, action: 5}
USES = {quicklink: ["osascript"], files: ["fsearch"], screenshots: ["defaults", "fsearch"], action: ["osascript", "pmset"]}


def seeded(seed):
    r = random.Random(seed)
    kind = r.choices(list(KINDS), list(KINDS.values()))[0]
    s = Scene(f"seed-{seed}")
    if r.random() < 0.05:
        s.drop(r.choice(USES[kind]))
    try:
        kind(r, s)
    except Mismatch as e:
        return f"seed {seed}: {e}"
    shutil.rmtree(s.root)
    return None


FOREVER = {"sleep_ms": 60_000}
SEARCH = {"op": "files", "query": "a", "roots": [], "extensions": [], "category": "", "limit": 5}
OPS = {
    "defaults": ({"op": "screenshots", "dirs": []}, 3),
    "fsearch": (SEARCH, 6),
    "osascript": ({"op": "restart"}, 8), "pmset": ({"op": "sleep"}, 8), "open": ({"op": "open_file", "path": "/x"}, 5),
}


def hangs(program, side):
    def case(s):
        op, limit = OPS[program]
        s.reply([program], "partial", noise=500_000, **FOREVER)
        result = s.run(side, op)
        check(result == [] or "error" in result, f"{result}")
        check(limit <= s.took < limit + GRACE, f"took {s.took:.1f}s, not {limit}s")
        check(not s.alive(), f"left {s.alive()} running")

    case.__name__ = f"{program}_hangs_{Path(side).name}"
    return case


def one_deadline(s, op, limit, started):
    result = s.run(BLOOD, op)
    check(limit <= s.took < limit + GRACE and not s.alive(), f"{op['op']}: {s.took:.1f}s, not {limit}s; left {s.alive()}")
    check(len(s.calls) == started, f"{op['op']}: {len(s.calls)} programs ran, not {started}")
    return result


def many_folders_hang(s):
    roots = [str(s.home / f"r{n}") for n in range(12)]
    for root in roots:
        Path(root).mkdir()
    s.reply(["fsearch"], "{}", **FOREVER)
    check(one_deadline(s, search_op(s, query="a", roots=roots), 6, 8) == [], "files from nowhere")


def slow_time_windows(s):
    s.reply(["fsearch"], '{"hits": []}', sleep_ms=1700)
    one_deadline(s, search_op(s, newest=True, roots=[str(s.home)]), 6, 4)


def slow_answers_keep_order(s):
    roots = [s.home / f"r{n}" for n in range(12)]
    found(s, *(root / f"a{n}.txt" for n, root in enumerate(roots)))
    rules = [{"has": [f'in:"{root}"'], "out": s.body(answer(root / f"a{n}.txt")), "sleep_ms": (12 - n) * 60} for n, root in enumerate(roots)]
    s.replies["fsearch"] = {"rules": rules}
    want = s.same(SEARCH | {"roots": [str(root) for root in roots], "limit": 50})
    check([f["name"] for f in want] == [f"a{n}.txt" for n in range(12)], f"{want}")
    check(s.took < 12 * 13 / 2 * 0.06 / 2, f"one after another: {s.took:.1f}s")


def child_survives_timeout(s):
    s.reply(["fsearch"], "", child=10, **FOREVER)
    s.run(RUST, SEARCH)
    check(s.took > 9.5, f"the Rust version now ends on time: {s.took:.1f}s")
    s.run(BLOOD, SEARCH)
    check(len(s.pids) == 2 and s.took < 6 + GRACE and not s.alive(), f"took {s.took:.1f}s, left {s.alive()}")


def child_keeps_pipe_open(s):
    one = found(s, s.home / "a.txt")
    s.reply(["fsearch"], answer(*[s.home / "gone.txt"] * 30_000, one), child=5)
    want = s.run(RUST, SEARCH)
    check(s.took > 4.5, f"the Rust version no longer waits for the pipe: {s.took:.1f}s")
    got = s.run(BLOOD, SEARCH)
    check(got == want and len(got) == 1 and s.took < GRACE, f"{len(got)} files after {s.took:.1f}s")
    check(len(s.alive()) == 1, "a finished program's own child was killed")


def big_output(s):
    one = found(s, s.home / "a.txt")
    s.reply(["fsearch"], answer(*[f"/gone/{n}" for n in range(200_000)], one), noise=8_000_000)
    check(len(s.same(SEARCH)) == 1, "the last file was lost")


def endless_output(s):
    for program, op in ("osascript", {"op": "restart"}), ("fsearch", SEARCH):
        s.reply([program], forever=True)
        got = s.run(BLOOD, op)
        check(got == [] or got["error"].endswith("printed more than 16 MB"), f"{got}")
        check(s.took < GRACE and not s.alive(), f"{program}: took {s.took:.1f}s, left {s.alive()}")


def closed_output(s):
    one = found(s, s.home / "a.txt")
    s.reply(["fsearch"], answer(one), close_out=True, noise=300_000)
    check(len(s.same(SEARCH)) == 1 and s.took < GRACE, f"took {s.took:.1f}s")


def closed_early(s):
    one = found(s, s.home / "a.txt")
    s.reply(["fsearch"], answer(one), sleep_ms=300)
    s.same(SEARCH)
    check(s.took < 0.3 + GRACE, f"took {s.took:.1f}s")


def asks_nothing(s):
    s.run(BLOOD, {"op": "screenshots", "dirs": []})
    check(s.calls and all((c["prompt"], c["locale"]) == ("0", "en_US.UTF-8") for c in s.calls), f"{s.calls}")


def search_op(s, **more):
    return {"op": "files", "query": "", "roots": [], "extensions": [], "category": "", "limit": 50} | more


def answer(*paths):
    return json.dumps({"hits": [{"path": str(p)} for p in paths]})


def found(s, *paths):
    for p in paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x")
    s.reply(["fsearch"], answer(*paths))
    return paths[-1]


def empty_query(s):
    found(s, s.home / "a.txt", s.home / "Makefile")
    want, _, got, _ = s.both(search_op(s))
    check(([f["name"] for f in want], [f["name"] for f in got]) == (["a.txt"], ["a.txt", "Makefile"]), f"{want} {got}")


def similar_home(s):
    found(s, Path(f"{s.home}2") / "a.txt")
    want, _, got, _ = s.both(search_op(s))
    check((want[0]["parent"], got[0]["parent"]) == ("~2", f"{s.home}2"), f"{want} {got}")


def nested_folders(s):
    found(s, s.home / "Desktop/shots/a.png")
    want, _, got, _ = s.both({"op": "screenshots", "dirs": ["~/Desktop/shots"]})
    check((len(want), len(got)) == (2, 1), f"{want} {got}")


def hostile_targets(s):
    s.reply(["osascript"])
    s.reply(["open"])
    refused = [{"op": "open_file", "path": "-aCalculator"}, {"op": "reveal", "path": "x"}, {"op": "open_file", "path": "https://example.com"}]
    refused += [{"op": "settings", "prefix": PREFIX, "pane": p} for p in ["", "a b", "x?y", "é", "a/b", "a:b", "x\ny"]]
    refused += [{"op": "app", "path": "-aCalculator"}, {"op": "app", "path": "Calculator.app"}]
    for browser in "default", "chrome", "safari":
        refused += [{"op": "quicklink", "browser": browser, "url": u, "answers": {"q": "-aCalculator", "e": ""}} for u in ["-aCalculator", "-", "--args", "{q}", "{e}{q}", "{e}-R"]]
    for op in refused:
        want, want_calls, got, calls = s.both(op)
        check(want is None and len(want_calls) == 1, f"{op}: the Rust version refuses it now")
        check(got == {"error": "refused"} and not calls, f"{op}: {got} {calls}")


def every_pane(s):
    check(len(PANES) > 30 and PREFIX.endswith(":"), f"{PREFIX} {PANES}")
    s.reply(["open"])
    for pane in PANES:
        s.same({"op": "settings", "prefix": PREFIX, "pane": pane})
        check(s.calls[0]["call"] == ["open", PREFIX + pane], f"{s.calls}")


def open_fails(s):
    s.reply(["open"], code=1)
    want, _, got, _ = s.both({"op": "open_file", "path": "/gone"})
    check(want is None and "error" in got, f"{want} {got}")


def short_path(s):
    """As at login or from Finder: PATH has only the system's folders, and the programs are elsewhere."""
    s.drop("open")
    s.reply(["open"])
    folder = s.home / ".local/bin"
    (folder / "open").symlink_to(STANDIN)
    more = [*map(str, OUTSIDE), str(folder)]
    system = ["/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    for path, want in (":".join(system), system + more), (None, system + more), ("", system + more), (f"{folder}:/bin:{folder}", [str(folder), "/bin", *map(str, OUTSIDE)]):
        got = s.run(BLOOD, {"op": "open_file", "path": "/x"}, path=path)
        check(got is None, f"open with PATH {path!r}: {got}")
        check(s.calls[0]["path"] == ":".join(want), f"{path!r} became {s.calls[0]['path']}")


def nothing_installed(s):
    for p in PROGRAMS + ["fsearch"]:
        s.drop(p)
    for op, _ in OPS.values():
        s.same(op)


class Daemon:
    """Plays the fsearch daemon: `reply` gets the query and gives the bytes to send, or None to close at once."""

    def __init__(self, s, reply):
        self.path = s.home / "Library/Application Support/FSearch/fsearch.sock"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.limits, self.reply = [], reply
        self.listener = socket.socket(socket.AF_UNIX)
        self.listener.bind(str(self.path))
        self.listener.listen(8)
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            try:
                peer, _ = self.listener.accept()
            except OSError:
                return
            with peer:
                query = json.loads(peer.makefile().readline())["q"]
                self.limits.append(int(re.search(r"limit:(\d+)", query)[1]))
                sent = self.reply(query)
                if sent is not None:
                    try:
                        peer.sendall(sent)
                    except OSError:
                        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.listener.close()
        self.path.unlink(missing_ok=True)


def best_hits(hits):
    ranked = sorted(hits, key=lambda h: -h["score"])
    return lambda query: json.dumps({"ok": True, "hits": ranked[: int(re.search(r"limit:(\d+)", query)[1])], "id": None}).encode() + b"\n"


def daemon_agrees(s):
    r = random.Random(1)
    places = ["Documents", "Documents/deep/er", "code/node_modules/x", "Library/Caches", ".hidden", "Pictures"]
    paths = [s.home / r.choice(places) / f"{r.choice(['plan', 'Plan b', 'plna', 'map'])}{n}.txt" for n in range(2500)]
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    asked = []
    for n in range(60):
        last, steps, count = r.choice(["", "", "documents", "plan"]), r.choice([1, 3, 40, 5000]), r.choice([0, 30, 999, 1000, 1001, 2500])
        chosen = r.sample(paths, count)
        chosen += r.sample(chosen, len(chosen) // 50)
        hits = [{"path": str(p) + some(r, 0.02, "gone"), "score": r.randrange(steps) - (steps if last and last in str(p).lower() else 0), "mtime": r.randrange(50)} for p in chosen]
        op = search_op(s, query=r.choice(["plan", "plan b", "map", "nowhere", "", "!plan"]), limit=r.choice([1, 20, 100]), roots=[str(s.home)], newest=r.random() < 0.2)
        reply = best_hits(hits)
        s.reply(["fsearch"], reply("limit:5000"))
        # The Rust version lists a file twice when fsearch does.
        want = s.run(BLOOD, op)
        with Daemon(s, reply) as d:
            got = s.run(BLOOD, op)
        check(got == want, f"{op} with a daemon\n  want {[f['name'] for f in want]}\n  got  {[f['name'] for f in got]}")
        check(not s.calls, f"a daemon runs, and the program was started too: {s.calls}")
        asked.append(d.limits)
    check([1000] in asked and [1000, 5000] in asked, f"only one way was tried: {asked}")


def daemon_fails(s):
    one = found(s, s.home / "a.txt")
    want = s.same(SEARCH)
    check(len(want) == 1, f"{one}: {want}")
    for reply in (lambda _: None), (lambda _: b""), (lambda _: b'{"hits": ['):
        with Daemon(s, reply):
            got = s.run(BLOOD, SEARCH)
        check(got == want and len(s.calls) == 1, f"{got} {s.calls}")
    left = Daemon(s, lambda _: None)
    left.listener.close()
    check(left.path.exists() and s.run(BLOOD, SEARCH) == want and len(s.calls) == 1, f"a socket nobody listens to: {s.calls}")


def daemon_hangs(s):
    found(s, s.home / "a.txt")
    with Daemon(s, lambda _: time.sleep(20)):
        check(s.run(BLOOD, SEARCH) == [] and 6 <= s.took < 6 + GRACE and not s.calls, f"took {s.took:.1f}s, ran {s.calls}")


HANGS = [hangs(p, side) for p in OPS for side in (RUST, BLOOD)] + [
    child_survives_timeout, child_keeps_pipe_open, many_folders_hang, slow_time_windows, slow_answers_keep_order, daemon_hangs,
]
SPECIAL = [
    big_output, closed_early, asks_nothing, empty_query, similar_home, nested_folders, hostile_targets, every_pane, open_fails,
    nothing_installed, short_path, endless_output, closed_output, daemon_agrees, daemon_fails,
]


def special(case):
    s = Scene(case.__name__)
    try:
        case(s)
    except Mismatch as e:
        return f"{case.__name__}: {e}"
    return None


only_standins_can_run()
with ThreadPoolExecutor(os.cpu_count()) as pool:
    wrong = [f for f in pool.map(seeded, range(SEEDS)) if f]
    print(f"seeded cases: {SEEDS}, results and recorded arguments compared; mismatches: {len(wrong)}", flush=True)
    failures = [f for f in pool.map(special, SPECIAL) if f]
with ThreadPoolExecutor(len(HANGS)) as pool:
    failures += [f for f in pool.map(special, HANGS) if f]
print(f"special cases: {len(SPECIAL) + len(HANGS)} ({len(HANGS)} about hanging), failed: {len(failures)}")
for f in (failures + wrong)[:10]:
    print(f[:3000])
if failures or wrong:
    print(f"kept: {WORK}")
    sys.exit(1)
shutil.rmtree(WORK)
