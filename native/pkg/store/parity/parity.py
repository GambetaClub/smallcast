import json
import os
import random
import re
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit(f"parity.py needs Python 3.10 or newer, not {sys.version.split()[0]}")

SEEDS = int(sys.argv[3]) if len(sys.argv) > 3 else 600
WORK = Path(tempfile.mkdtemp(prefix="parity-"))
WORK.chmod(0o755)
BLOOD, RUST = (shutil.copy(program, WORK / name) for program, name in zip(sys.argv[1:3], ["blood", "rust"]))

ID = r"[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
TIME = r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{3}|\.\d{6}|\.\d{9})?\+00:00"
OLD = "2026-01-01T00:00:00Z"
# Decided in docs/adr/0003: the settings of the commands that are gone. The Rust version always writes them, ours only keeps what a file has.
GONE = ("show_vite_inline", "show_docker_inline", "github_repos")


class Mismatch(Exception):
    pass


def check(ok, what):
    if not ok:
        raise Mismatch(what)


def mask(text):
    return re.sub(f'"{TIME}"', '"TIME"', re.sub(f'"{ID}"', '"ID"', text))


def run(program, base, ops, home=None, **options):
    base.mkdir(exist_ok=True)
    home = home or base
    script = base / "ops.json"
    script.write_text(json.dumps(ops))
    root = base / "smallcast"
    if program == BLOOD:
        argv = [BLOOD, root, home, script]
    else:
        argv = [RUST, script]
        if sys.platform == "darwin":
            support = home / "Library/Application Support"
            support.parent.mkdir(exist_ok=True)
            support.unlink(missing_ok=True)
            support.symlink_to(base)
    env = {"HOME": str(home), "XDG_DATA_HOME": str(base)}
    done = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=30, **options)
    results = [json.loads(mask(line), parse_float=str) for line in done.stdout.split("\n") if line]
    return done, results


def results_of(program, base, ops, home=None, **options):
    done, results = run(program, base, ops, home, **options)
    check(done.returncode == 0, f"{Path(program).name} exited {done.returncode}: {done.stderr}")
    return results


def without_gone(config):
    return {k: v for k, v in config.items() if k not in GONE}


def comparable(op, result):
    if op["op"] in ("config", "set_config") and result != {"error": True}:
        return without_gone(result)
    if op["op"] != "skills":
        return result
    # The Rust version leaves skills of one name, and a skill and a link to it, in directory order.
    out = []
    for _, tie in groupby(result, lambda s: (s["source"] == "user", s["name"].lower())):
        paths = [(Path(s["path"]).resolve(), s) for s in tie]
        out += sorted([s | {"path": str(p), "id": f"{s['source']}:{p.parent.name}"} for p, s in paths], key=lambda s: s["path"])
    return out


def files(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def saved_config(data):
    config = json.loads(data)
    as_saved = lambda value: json.dumps(value, indent=2, ensure_ascii=False).encode()
    return as_saved(without_gone(config)) if as_saved(config) == data else data


def rejoin(root):
    """Puts what this version keeps out of the backed-up files back where the Rust version has it."""
    rejoin_synced(root)
    for private in root.glob("workspaces/*/snippets.private.json"):
        shared = private.with_name("snippets.json")
        items = json.loads(shared.read_text())
        check(not any(x["sensitive"] for x in items), f"a sensitive snippet in {shared}: {items}")
        for x in json.loads(private.read_text()):
            before = x.pop("placed_after")
            check(x["sensitive"] and x["id"] not in [i["id"] for i in items], f"not only sensitive ones in {private}")
            items.insert([i["id"] for i in items].index(before) + 1 if before else 0, x)
        shared.write_text(json.dumps(items, indent=2, ensure_ascii=False))
        private.unlink()


def rejoin_synced(root):
    config, state = root / "config.json", root / "backup_state.json"
    if not state.exists():
        return
    text = json.loads(config.read_text())
    backup = text["backup"]
    check(backup["last_synced_ms"] is None and backup["last_error"] is None, f"the last backup is in the settings: {backup}")
    backup.update(json.loads(state.read_text()))
    config.write_text(json.dumps(text, indent=2, ensure_ascii=False))
    state.unlink()


def event_line(line):
    try:
        return json.loads(line, parse_float=str)
    except ValueError:
        return line


def parsed(name, data):
    text = mask(data.decode())
    if name.endswith(".jsonl"):
        return [event_line(line) for line in text.split("\n")]
    return json.loads(text, parse_float=str, object_pairs_hook=lambda pairs: ("object", pairs))


def same_files(want_root, got_root):
    rejoin(got_root)
    want, got = files(want_root), files(got_root)
    check(want.keys() == got.keys(), f"files {sorted(want)} != {sorted(got)}")
    for side in want, got:
        if "config.json" in side:
            side["config.json"] = saved_config(side["config.json"])
    for name in want:
        a, b = parsed(name, want[name]), parsed(name, got[name])
        check(a == b, f"{name}\n  want {a}\n  got  {b}")
        if name.endswith(".json"):
            check(mask(want[name].decode()) == mask(got[name].decode()), f"{name}: same JSON, other bytes")


def private(root):
    for p in [root, *root.rglob("*")]:
        want = 0o700 if p.is_dir() else 0o600
        check(p.stat().st_mode & 0o777 == want, f"{p} has mode {p.stat().st_mode & 0o777:o}")


WORDS = [
    "alpha", "Beta", "GAMMA", "déjà", "ÀÉ", "日本", "😀", "e\u0301", '"', "\\", "/", "\n", "\r\n", "\t", "\b", "\f", "\0",
    "\x1f", "\x7f", "\u2028", "\u00a0", "\u3000", " ", "<&>", "{x}", "\ufeff", "0", "null",
]


def words(r, most=5):
    return "".join(r.choice(WORDS) for _ in range(r.randint(0, most)))


def url(r):
    parts = [
        "https://example.com/", "?q=", '{argument name="q"}', '{argument name="q w" default="x"}', "{argument}", "{plain}",
        '{argument default="x" name="last"}', '{argument name="open}', '{argument name=""}', '{argument name="é"', "}", "é",
    ]
    return "".join(r.choice(parts) for _ in range(r.randint(1, 5)))


def some(r, value):
    return {} if r.random() < 0.4 else value


def keyword(r):
    return some(r, {"keyword": r.choice([None, "", "  ", "\u00a0", "kw", words(r)])})


def shuffled(r, value):
    pairs = list(value.items())
    r.shuffle(pairs)
    return dict(pairs)


def stored_item(r, n, body):
    item = {"id": f"old-{n}", "name": words(r), body: words(r), "created_at": OLD, "updated_at": OLD}
    item |= some(r, {"deleted": r.random() < 0.3}) | some(r, {"rev": r.choice([0, 7, 2**53 + 1])}) | keyword(r)
    if body == "text":
        item |= some(r, {"sensitive": r.random() < 0.5})
    else:
        item |= some(r, {"open_in": r.choice(["default_browser", "chrome", "safari"])})
    return shuffled(r, item)


def stored_config(r):
    config = {"active_workspace": "w1", "workspaces": [{"id": "w1", "name": words(r)}]}
    config["workspaces"][0] |= some(r, {"color": r.choice([None, "#fff"])})
    for flag in ["show_vite_inline", "show_docker_inline", "show_snippets_inline", "check_updates_on_launch"]:
        config |= some(r, {flag: r.random() < 0.5})
    for folders in "screenshot_dirs", "github_repos":
        config |= some(r, {folders: [words(r) for _ in range(r.randint(0, 2))]})
    backup = some(r, {"enabled": True}) | some(r, {"branch": "b"}) | some(r, {"last_error": r.choice([None, "e"])})
    config |= some(r, {"backup": backup | some(r, {"last_synced_ms": r.choice([None, 1])})})
    return shuffled(r, config)


def dump(r, path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=r.random() < 0.5, indent=r.choice([None, 1, 4])))


def seed_store(r, root):
    dump(r, root / "config.json", stored_config(r))
    dump(r, root / "workspaces/w1/snippets.json", [stored_item(r, n, "text") for n in range(r.randint(0, 5))])
    dump(r, root / "workspaces/w1/quicklinks.json", [stored_item(r, n, "url") for n in range(r.randint(0, 5))])
    entries = [
        shuffled(r, {"id": f"clip-{n}", "text": f"{n}{words(r)}", "copied_at": OLD} | some(r, {"char_count": n}))
        for n in range(r.choice([0, 3, 199, 205]))
    ]
    dump(r, root / "clipboard.json", entries)
    lines = r.choices(["", "{}", "[1]", "{broken", '{"kind":"open"}', '{"kind":"open","ts":1.5}'], k=r.randint(0, 6))
    (root / "analytics.jsonl").write_text("".join(line + r.choice(["\n", "\r\n"]) for line in lines))


def seed_home(r, home):
    home.mkdir()
    if r.random() < 0.5:
        (home / "Pictures/Screenshots").mkdir(parents=True)
    dirs = [home / ".claude/skills" / f"own{n}" for n in range(r.randint(0, 3))]
    for plugin in ["one", "two"][: r.randint(0, 2)]:
        dirs += [home / f".claude/plugins/cache/market/{plugin}/1.0/skills/s{n}" for n in range(r.randint(1, 3))]
    bodies = []
    for n, d in enumerate(dirs):
        d.mkdir(parents=True)
        body = d / "SKILL.md"
        body.write_bytes(skill(r, n).encode())
        bodies.append(str(body))
    if dirs and r.random() < 0.5:
        (home / ".claude/skills").mkdir(parents=True, exist_ok=True)
        (home / ".claude/skills/zlink").symlink_to(dirs[-1])
    return bodies


def skill(r, n):
    end = r.choice(["\n", "\r\n"])
    q = r.choice(["", '"', "'"])
    lines = [r.choice(["---", "--- ", "\ufeff---", "----", "# none"])]
    lines += r.sample([f"name: {q}Skill {n}{q}", "description: says é", "other: x", "name:", "", "  more", "\tand more "], 5)
    lines += [r.choice(["---", " ---\u00a0", "", "--"]), "", "\u3000# Body", words(r)]
    return end.join(lines)


def export(r, path):
    entries = []
    for _ in range(r.randint(0, 6)):
        entry = some(r, {"name": r.choice([words(r), 3])}) | keyword(r)
        entry |= r.choice([{"text": words(r)}, {"link": url(r)}, {"url": url(r)}, {"link": 1, "url": url(r)}, {}])
        entry |= some(r, {"openWith": r.choice(["com.google.Chrome", "com.apple.Safari", "org.other", None])})
        entries.append(r.choice([entry, entry, entry, entry, 5]))
    path.write_text(r.choice([json.dumps(entries)] * 8 + ["{}", "[", ""]))
    return str(path)


def event(r):
    day = 86_400_000
    kind = r.choice(["App", "Snippet", "Command"])
    data = some(r, {"kind": kind, "name": f"{kind} {r.randint(0, 6)}"}) | some(r, {"success": r.choice([True, False, 1])})
    data |= some(r, {"q": r.choice(["Ab", " ab ", "É", "\u00a0é", "", 4, words(r)])})
    data |= some(r, {"dwell_ms": r.choice([5, 1200, -1, 2.5, 10**12])}) | some(r, {"nested": [1.0, {"z": None, "a": words(r)}]})
    return {
        "ts": 1_700_000_000_000 + r.randint(0, 45) * day + r.randint(0, day),
        "session_id": words(r),
        "kind": r.choice(["open", "open", "execute", "execute", "execute", "no_results", "close"]),
        "data": r.choice([data] * 9 + [None]),
    }


def target(r):
    return r.choice([{"nth": r.randint(0, 6)}, {"nth": 0}, {"id": f"old-{r.randint(0, 5)}"}])


def operation(r, home, skills):
    snippet = lambda: keyword(r) | some(r, {"sensitive": r.random() < 0.5})
    link = lambda: keyword(r) | some(r, {"open_in": r.choice(["default_browser", "chrome", "safari"])})
    kinds = [
        lambda: {"op": "create_snippet", "name": words(r), "text": words(r, 20)} | snippet(),
        lambda: {"op": "update_snippet"} | target(r) | some(r, {"name": words(r)}) | some(r, {"text": words(r)}) | snippet(),
        lambda: {"op": "delete_snippet"} | target(r),
        lambda: {"op": "create_quicklink", "name": words(r), "url": url(r)} | link(),
        lambda: {"op": "update_quicklink"} | target(r) | some(r, {"name": words(r)}) | some(r, {"url": url(r)}) | link(),
        lambda: {"op": "delete_quicklink"} | target(r),
        lambda: {"op": "items"},
        lambda: {"op": "config"},
        lambda: {"op": "set_config"} | some(r, {"enable_recommendations": r.random() < 0.5}) | some(r, {"remote": words(r)})
        | some(r, {"last_synced_ms": r.choice([None, 2**53 + 1])}) | some(r, {"last_error": r.choice([None, words(r)])})
        | some(r, {"screenshot_dirs": [words(r) for _ in range(r.randint(0, 3))]}),
        lambda: {"op": "import", "path": export(r, home / f"export-{r.randrange(10**9)}.json")},
        lambda: {"op": "clip_record", "text": r.choice(["a", "b", "c", words(r), "é" * 25_000, "é" * 25_000 + "x"])},
        lambda: {"op": "clip_record", "text": r.choice(["a", "b", "c", words(r)])},
        lambda: {"op": "clip_delete", "nth": r.randint(0, 3)},
        lambda: {"op": "clip_entries"},
        lambda: {"op": "append", "events": [event(r) for _ in range(r.randint(0, 12))]},
        lambda: {"op": "append", "events": [event(r) for _ in range(r.randint(0, 12))]},
        lambda: {"op": "recent", "limit": r.randint(0, 20)},
        lambda: {"op": "summary"},
        lambda: {"op": r.choice(["clip_clear", "clear_events"])} if r.random() < 0.3 else {"op": "summary"},
        lambda: {"op": "skills"},
        lambda: {"op": "skill_body", "path": r.choice(skills + [str(home / "none")])},
    ]
    return r.choice(kinds)()


def sequence(seed):
    r = random.Random(seed)
    base = WORK / f"seed-{seed}"
    base.mkdir()
    home = base / "home"
    skills = seed_home(r, home)
    seeded = r.random() < 0.5
    if seeded:
        seed_store(r, base / "start")
    parts = [[operation(r, home, skills) for _ in range(r.randint(3, 8))] for _ in range(3)]
    try:
        reference = None
        for order in ["RRR", "BBB", "RBR", "BRB"]:
            work = base / order
            work.mkdir()
            if seeded:
                shutil.copytree(base / "start", work / "smallcast")
            results = []
            for who, ops in zip(order, parts):
                if who == "R" and order != "RRR":
                    rejoin(work / "smallcast")
                results += results_of(BLOOD if who == "B" else RUST, work, ops, home)
            if order == "RRR":
                reference = results
                continue
            for op, want, got in zip(sum(parts, []), reference, results, strict=True):
                check(comparable(op, want) == comparable(op, got), f"{order} {op}\n  want {want}\n  got  {got}")
            (work / "smallcast").mkdir(exist_ok=True)
            (base / "RRR/smallcast").mkdir(exist_ok=True)
            if order == "BBB" and not seeded:
                private(work / "smallcast")
            if order == "BBB" and seeded:
                was, now = (json.loads((side / "smallcast/config.json" if side == work else side / "start/config.json").read_text()) for side in (base, work))
                check({k: v for k, v in was.items() if k in GONE} == {k: v for k, v in now.items() if k in GONE}, f"settings of old commands changed: {was} {now}")
            same_files(base / "RRR/smallcast", work / "smallcast")
    except Mismatch as e:
        return f"seed {seed}: {e}"
    shutil.rmtree(base)
    return None


SNIPPET = {"id": "s", "name": "n", "text": "t", "created_at": OLD, "updated_at": OLD}
LINK = {"id": "q", "name": "n", "url": "u", "created_at": OLD, "updated_at": OLD}
CLIP = {"id": "c", "text": "t", "copied_at": OLD}
CONFIG = {"active_workspace": "w", "workspaces": [{"id": "w", "name": "W"}], "screenshot_dirs": []}
STORE = {
    "config.json": (CONFIG, [{"op": "set_config", "remote": "r"}]),
    "workspaces/w/snippets.json": ([SNIPPET], [{"op": "create_snippet", "name": "a", "text": "b"}, {"op": "delete_snippet", "id": "s"}]),
    "workspaces/w/quicklinks.json": ([LINK], [{"op": "create_quicklink", "name": "a", "url": "b"}, {"op": "delete_quicklink", "id": "q"}]),
    "clipboard.json": ([CLIP], [{"op": "clip_record", "text": "new"}, {"op": "clip_clear"}]),
}
RUST_REPLACES = {"config.json", "clipboard.json"}


def store_at(base):
    root = base / "smallcast"
    for name, (value, _) in STORE.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
    return root


def recovers(base, name, damage):
    root = base / "smallcast"
    path = root / name
    kept = [Path(f"{path}.damaged-{n}") for n in (1, 2)]
    for n in range(2):
        path.write_bytes(damage((json.dumps(STORE[name][0])).encode()))
        damaged = path.read_bytes()
        others = {k: v for k, v in files(root).items() if k != name}
        ask = "damaged" if name == "config.json" else "clip_damaged"
        done, _ = run(BLOOD, base, [{"op": ask}, {"op": "items"}])
        told, items = (json.loads(line) for line in done.stdout.splitlines())
        check(told["path"] == str(path) and told["kept_as"] == str(kept[n]) and told["why"], f"{name}: told {told}")
        check(items["snippets"][0]["id"] == "s" and items["quicklinks"][0]["id"] == "q", f"{name}: items vanished: {items}")
        after = files(root)
        check(kept[n].read_bytes() == damaged and kept[n].stat().st_mode & 0o777 == 0o600, f"{name}: the damaged file was not kept")
        check(others.items() <= after.items(), f"{name}: another file changed")
        check(results_of(BLOOD, base, [{"op": ask}]) == [None], f"{name}: told again")
    results = results_of(BLOOD, base, STORE[name][1])
    check({"error": True} not in results, f"{name}: {results}")


def refuses(base, name, options=None):
    root = base / "smallcast"
    before = files(root)
    results = results_of(BLOOD, base, STORE[name][1], **(options or {}))
    check(all(r == {"error": True} for r in results), f"{name}: accepted {results}")
    check(files(root) == before, f"{name}: files changed")


def broken_file(base, damage):
    for name in STORE:
        ours, theirs = base / f"b-{Path(name).stem}", base / f"r-{Path(name).stem}"
        for side in ours, theirs:
            path = store_at(side) / name
            path.write_bytes(damage(path.read_bytes()))
        if name in RUST_REPLACES:
            recovers(ours, name, damage)
        else:
            refuses(ours, name)
        damaged = (theirs / "smallcast" / name).read_bytes()
        results = results_of(RUST, theirs, STORE[name][1])
        kept = (theirs / "smallcast" / name).read_bytes() == damaged
        check(kept == (name not in RUST_REPLACES), f"{name}: the Rust version changed what it does")
        if name not in RUST_REPLACES:
            check(all(r == {"error": True} for r in results), f"{name}: Rust accepted {results}")


def truncated(base):
    broken_file(base, lambda data: data[:-1])


def empty(base):
    broken_file(base, lambda data: b"")


def missing_required(base):
    broken_file(base, lambda data: data.replace(b'"name"', b'"nom"').replace(b'"copied_at"', b'"at"'))


def lone_surrogate(base):
    broken_file(base, lambda data: data.replace(b'"n"', b'"\\ud800"').replace(b'"W"', b'"\\ud800"').replace(b'"t"', b'"\\ud800"'))


def missing_optional(base):
    ops = [op for _, ops in STORE.values() for op in ops]
    for side, program in ("b", BLOOD), ("r", RUST):
        store_at(base / side)
        results_of(program, base / side, ops[:-1])
    same_files(base / "r/smallcast", base / "b/smallcast")


def unknown_fields(base):
    extra = ["future", "zz"]
    text = '"future": [1.50, {"b": 1, "a": 12345678901234567890123}], "zz": null'
    changed = {
        "config.json": [{"op": "set_config", "remote": "r"}],
        "workspaces/w/snippets.json": [{"op": "update_snippet", "id": "s", "name": "x"}, {"op": "delete_snippet", "id": "s"}],
        "workspaces/w/quicklinks.json": [{"op": "update_quicklink", "id": "q", "url": "x"}, {"op": "delete_quicklink", "id": "q"}],
        "clipboard.json": [{"op": "clip_record", "text": "new"}, {"op": "clip_record", "text": "t"}],
    }
    for side, program in ("b", BLOOD), ("r", RUST):
        root = store_at(base / side)
        for name in STORE:
            path = root / name
            path.write_text(re.sub(r"\{(?=\")", "{" + text + ", ", path.read_text()).replace('"screenshot_dirs"', f'"backup": {{{text}}}, "screenshot_dirs"'))
        results_of(program, base / side, sum(changed.values(), []))
    known_only = lambda pairs: ("object", [p for p in pairs if p[0] not in (*extra, *GONE)])
    for name in STORE:
        ours, theirs = (mask((base / side / "smallcast" / name).read_text()) for side in "br")
        check("future" not in theirs, f"{name}: the Rust version now keeps unknown fields")
        check(ours.count('"future"') == {"config.json": 3}.get(name, 1), f"{name}: unknown fields lost\n{ours}")
        for value in ["12345678901234567890123", "1.50", '"zz": null']:
            check(ours.count(value) == ours.count('"future"'), f"{name}: {value} changed\n{ours}")
        a = json.loads(ours, object_pairs_hook=known_only)
        b = json.loads(theirs, object_pairs_hook=known_only)
        check(a == b, f"{name}\n  want {b}\n  got  {a}")


def half_written_temp(base):
    ops = [op for _, ops in STORE.values() for op in ops]
    for side, program in ("b", BLOOD), ("r", RUST):
        root = store_at(base / side)
        for name in STORE:
            (root / f"{name}.tmp").write_text('[{"id": "ha')
        results_of(program, base / side, ops)
    same_files(base / "r/smallcast", base / "b/smallcast")


def read_only(base):
    ops = [op for _, ops in STORE.values() for op in ops]
    for side in "br":
        root = store_at(base / side)
        (base / side / "ops.json").write_text("")
        (base / side / "ops.json").chmod(0o666)
        for d in [root, *(p for p in root.rglob("*") if p.is_dir())]:
            d.chmod(0o555)
    user = {"user": 65534, "group": 65534, "extra_groups": []} if os.getuid() == 0 else {}
    for name in STORE:
        refuses(base / "b", name, user)
    before = files(base / "r/smallcast")
    results_of(RUST, base / "r", ops, **user)
    check(files(base / "r/smallcast") == before, "the Rust version changed a read-only store")
    for side in "br":
        for d in [base / side / "smallcast", *(base / side / "smallcast").rglob("*")]:
            d.chmod(0o755)


def small_files(handler):
    def prepare():
        signal.signal(signal.SIGXFSZ, handler)
        resource.setrlimit(resource.RLIMIT_FSIZE, (8192, 8192))

    return {"preexec_fn": prepare, "restore_signals": False}


BIG = [{"op": "create_snippet", "name": "big", "text": "x" * 20_000}]


def killed_mid_write(base):
    root = store_at(base)
    before = files(root)
    done, _ = run(BLOOD, base, BIG, **small_files(signal.SIG_DFL))
    check(done.returncode == -signal.SIGXFSZ, f"was not killed: {done.returncode}")
    after = files(root)
    check(len(after.pop("workspaces/w/snippets.json.tmp", b"")) == 8192 and after == before, "a crash changed the store")
    results_of(BLOOD, base, BIG)
    check(set(files(root)) == set(before), "the temp file was left behind")


def disk_full(base):
    root = store_at(base)
    before = files(root)
    results = results_of(BLOOD, base, BIG, **small_files(signal.SIG_IGN))
    check(results == [{"error": True}] and files(root) == before, f"a full disk changed the store: {results}")


def two_writers(base):
    root = store_at(base)
    ops = [{"op": "create_snippet", "name": "a", "text": "b"}, {"op": "clip_record", "text": "%d %d"}, {"op": "append", "events": [event(random.Random(1))]}]
    script = lambda who: [op | ({"text": f"{who} {n}"} if op["op"] == "clip_record" else {}) for n in range(40) for op in ops]
    sides = [base / f"home{n}" for n in range(4)]
    for side in sides:
        side.mkdir()
        (side / "smallcast").symlink_to(root)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda side: results_of(BLOOD, side, script(side.name)), sides))
    counts = [len(json.loads((root / name).read_text())) for name in ["workspaces/w/snippets.json", "clipboard.json"]]
    counts.append(len((root / "analytics.jsonl").read_text().split("\n")) - 1)
    check(counts == [161, 161, 160], f"writes were lost: {counts}")


def cut_event_line(base):
    ops = [{"op": "append", "events": [event(random.Random(1))]}, {"op": "summary"}]
    counts = {}
    for side, program in ("b", BLOOD), ("r", RUST):
        (store_at(base / side) / "analytics.jsonl").write_text('{"kind":"open"}\n{"kind":"op')
        counts[side] = results_of(program, base / side, ops)[1]["total_events"]
    check(counts == {"b": 2, "r": 1}, f"events counted: {counts}")


def missing_config(base):
    found = {}
    for side, program in ("b", BLOOD), ("r", RUST):
        root = store_at(base / side)
        (root / "config.json").unlink()
        (root / "workspaces/a").mkdir()
        (root / "workspaces/gone").symlink_to("nowhere")
        os.utime(root / "workspaces/a", (0, 0))
        config, items = results_of(program, base / side, [{"op": "config"}, {"op": "items"}])
        found[side] = ([w["id"] for w in config["workspaces"]], config["active_workspace"], len(items["snippets"]))
    check(found == {"b": (["w", "a"], "w", 1), "r": (["personal"], "personal", 0)}, f"{found}")


def rev_at_maximum(base):
    top = 2**64 - 1
    ops = [{"op": "update_snippet", "id": "s", "name": "x"}, {"op": "delete_snippet", "id": "s"}]
    ops += [{"op": "update_quicklink", "id": "q", "name": "x"}, {"op": "delete_quicklink", "id": "q"}]
    for op in ops:
        for side, program, want in ("b", BLOOD, top), ("r", RUST, 0):
            root = store_at(base / f"{op['op']}-{side}")
            name = "snippets" if op["id"] == "s" else "quicklinks"
            path = root / f"workspaces/w/{name}.json"
            path.write_text(json.dumps([STORE[f"workspaces/w/{name}.json"][0][0] | {"rev": top}]))
            results_of(program, root.parent, [op])
            check(json.loads(path.read_text())[0]["rev"] == want, f"{op['op']} {side}: {path.read_text()}")


def append_on_full_disk(base):
    opened = {"op": "append", "events": [{"ts": 1_700_000_000_000, "session_id": "s", "kind": "open", "data": None}]}
    long = {"op": "append", "events": opened["events"] + [{"ts": 1, "session_id": "s", "kind": "execute", "data": {"q": "é" * 9000}}]}
    root = store_at(base)
    results_of(BLOOD, base, [opened])
    before = files(root)
    check(results_of(BLOOD, base, [long], **small_files(signal.SIG_IGN)) == [{"error": True}] and files(root) == before, "a partial event was left")
    summary = results_of(BLOOD, base, [opened, {"op": "summary"}])[1]
    check(summary["total_events"] == 2, f"{summary}")


def unreadable_event_line(base):
    line = b'{"kind":"open","ts":1700000000000}\n'
    log = line + b'{"kind":"\xc3\n' + b'{"kind":"open","q":"\xff"}\n' + b"{broken\n" + line
    counts = {}
    for side, program in ("b", BLOOD), ("r", RUST):
        (store_at(base / side) / "analytics.jsonl").write_bytes(log)
        summary, recent = results_of(program, base / side, [{"op": "summary"}, {"op": "recent", "limit": 9}])
        counts[side] = (summary["total_events"], len(recent))
    check(counts == {"b": (2, 2), "r": (0, 0)}, f"events read: {counts}")


def too_large_setting(base):
    root = store_at(base)
    before = files(root)
    over, kept, limit = results_of(BLOOD, base, [{"op": "set_config", "auto_interval_min": n} for n in (2**32,)] + [{"op": "config"}, {"op": "set_config", "auto_interval_min": 2**32 - 1}])
    check(over == {"error": True} and kept["backup"]["auto_interval_min"] == 10, f"{over} {kept}")
    check(limit["backup"]["auto_interval_min"] == 2**32 - 1 and files(root) != before, f"{limit}")
    check(results_of(BLOOD, base, [{"op": "damaged"}, {"op": "config"}]) == [None, limit], "a saved config could not be read")


EXPORT = [{"name": "s", "text": "t"}, {"name": "q", "url": "u" * 9000}]


def import_on_full_disk(base):
    for side, program, want in ("b", BLOOD, 2), ("r", RUST, 3):
        root = store_at(base / side)
        before = files(root)
        (base / side / "export.json").write_text(json.dumps(EXPORT))
        ops = [{"op": "import", "path": str(base / side / "export.json")}]
        check(results_of(program, base / side, ops, **small_files(signal.SIG_IGN)) == [{"error": True}], f"{side}: imported on a full disk")
        check(program == RUST or files(root) == before, "a failed import changed the store")
        results_of(program, base / side, ops)
        snippets = json.loads((root / "workspaces/w/snippets.json").read_text())
        check(len(snippets) == want, f"{side}: {len(snippets)} snippets after a second try")


def import_beside_locked_file(base):
    root = store_at(base)
    folder = root / "workspaces/w"
    for p in [base, *base.rglob("*")]:
        p.chmod(0o777 if p.is_dir() else 0o666)
    (base / "export.json").write_text(json.dumps(EXPORT))
    options = {}
    if sys.platform == "darwin":
        os.chflags(folder / "quicklinks.json", 2)
    elif os.getuid() == 0:
        os.chown(folder / "snippets.json", 65534, 65534)
        folder.chmod(0o1777)
        options = {"user": 65534, "group": 65534, "extra_groups": []}
    else:
        return print("import_beside_locked_file needs macOS or root: skipped")
    (base / "ops.json").touch()
    (base / "ops.json").chmod(0o666)
    results = results_of(BLOOD, base, [{"op": "import", "path": str(base / "export.json")}, {"op": "items"}], **options)
    if sys.platform == "darwin":
        os.chflags(folder / "quicklinks.json", 0)
    check(results[0] == {"error": True} and len(results[1]["snippets"]) == 1 == len(results[1]["quicklinks"]), f"{results}")
    check(set(files(root)) == set(STORE), f"left behind: {sorted(files(root))}")


def modes(base):
    ops = [op for _, ops in STORE.values() for op in ops] + [{"op": "append", "events": [event(random.Random(1))]}]
    results_of(BLOOD, base / "new", ops)
    private(base / "new/smallcast")
    root = store_at(base / "old")
    (root / "analytics.jsonl").write_text("")
    for p in [root, *root.rglob("*")]:
        p.chmod(0o755 if p.is_dir() else 0o644)
    results_of(BLOOD, base / "old", ops)
    for p in [root, *root.rglob("*")]:
        want = 0o755 if p.is_dir() else 0o600
        check(p.stat().st_mode & 0o777 == want, f"{p} has mode {p.stat().st_mode & 0o777:o}")


def far_dates(base):
    last_day = 8_210_266_876_799
    opens = [0, 253_402_300_799, 253_402_300_800, last_day, last_day + 1, 2**64 // 1000]
    body = base / "home/.claude/skills/old/SKILL.md"
    body.parent.mkdir(parents=True)
    body.write_text("x")
    os.utime(body, (-1000, -1000))
    got = {}
    for side, program in ("b", BLOOD), ("r", RUST):
        root = store_at(base / side)
        (root / "analytics.jsonl").write_text("".join(json.dumps({"kind": "open", "ts": s * 1000 + 615 * (s > last_day + 1)}) + "\n" for s in opens))
        got[side] = results_of(program, base / side, [{"op": "summary"}, {"op": "skills"}], base / "home")
    check(got["b"] == got["r"] and len(got["b"][0]["daily_opens"]) == 4, f"{got}")


SHARED, HIDDEN = "workspaces/w/snippets.json", "workspaces/w/snippets.private.json"


def lists(shared, private=None):
    return {SHARED: shared} | ({} if private is None else {HIDDEN: private})


def plain(name, **more):
    return SNIPPET | {"id": name, "name": name, "text": f"text of {name}", "rev": 1, "sensitive": False} | more


def secret(name, after=None, **more):
    return plain(name, sensitive=True) | ({} if after is None else {"placed_after": after}) | more


def put(base, lists):
    root = store_at(base)
    for name, value in lists.items():
        (root / name).write_text(json.dumps(value))
    return root


def seen(base):
    return [(x["id"], x["text"], x["sensitive"]) for x in results_of(BLOOD, base, [{"op": "items"}])[0]["snippets"]]


def named(root, name):
    return [x["id"] for x in json.loads((root / name).read_text())]


def in_two_files(base):
    """What `snippets.json` and the private file hold, what the app shows, and what is in each after a save."""
    a, b, one = plain("a"), plain("b"), lambda name, text=None, sensitive=False: (name, text or f"text of {name}", sensitive)
    newer = lambda **more: plain("s", rev=3, text="new", **more)
    cases = {
        "in one list": (lists([secret("r"), a, secret("s"), b, secret("t")]), [one("r", None, True), one("a"), one("s", None, True), one("b"), one("t", None, True)], "ab", "rst"),
        "copied but not removed": (lists([a, secret("s"), b], [secret("s", "a")]), [one("a"), one("s", None, True), one("b")], "ab", "s"),
        "marked but not removed": (lists([a, plain("s"), b], [secret("s", "a", rev=2)]), [one("a"), one("s", None, True), one("b")], "ab", "s"),
        "unmarked but not added": (lists([a, b], [secret("s", "a", rev=2, sensitive=False)]), [one("a"), one("s"), one("b")], "asb", ""),
        "unmarked but not removed": (lists([a, plain("s", rev=2), b], [secret("s", "a", rev=2, sensitive=False)]), [one("a"), one("s"), one("b")], "asb", ""),
        "older elsewhere": (lists([a, plain("s", text="old"), b], [secret("s", "a", rev=2)]), [one("a"), one("s", None, True), one("b")], "ab", "s"),
        "as old elsewhere": (lists([a, plain("s", text="old"), b], [secret("s", "a")]), [one("a"), one("s", None, True), one("b")], "ab", "s"),
        "newer elsewhere": (lists([a, newer(), b], [secret("s", "a", rev=2)]), [one("a"), one("s-kept", "text of s", True), one("s", "new"), one("b")], "asb", ["s-kept"]),
        "newer and the same": (lists([a, plain("s", rev=3), b], [secret("s", "a", rev=2)]), [one("a"), one("s"), one("b")], "asb", ""),
        "deleted elsewhere": (lists([a, newer(deleted=True), b], [secret("s", "a", rev=2)]), [one("a"), one("s-kept", "text of s", True), one("b")], "asb", ["s-kept"]),
        "neighbour gone": (lists([a, b], [secret("s", "gone"), secret("t", "s")]), [one("a"), one("b"), one("s", None, True), one("t", None, True)], "ab", "st"),
        "only private": (lists([], [secret("s", ""), secret("t", "s")]), [one("s", None, True), one("t", None, True)], "", "st"),
    }
    for number, (what, (files_there, shown, shared, private_ones)) in enumerate(cases.items()):
        side = base / str(number)
        side.mkdir()
        root = put(side, files_there)
        before = files(root)
        check(seen(side) == shown, f"{what}: {seen(side)}")
        check(files(root) == before, f"{what}: a look changed the files")
        results_of(BLOOD, side, [{"op": "create_snippet", "name": "new", "text": "new"}])
        check(named(root, SHARED)[:-1] == list(shared), f"{what}: shared {named(root, SHARED)}")
        check((named(root, HIDDEN) if (root / HIDDEN).exists() else []) == list(private_ones), f"{what}: private")
        check(seen(side)[:-1] == shown, f"{what}: after a save {seen(side)}")
        check([x["id"] for x in json.loads((root / SHARED).read_text()) if x["sensitive"]] == [], what)


def interrupted_move(base):
    """The save stops between its files, where a crash could: the folder must show the old list or the new one."""
    start = lists([plain("a"), plain("s"), plain("b")], [secret("t", "b")])
    changes = {
        "mark": {"op": "update_snippet", "id": "s", "sensitive": True, "text": "new"},
        "unmark": {"op": "update_snippet", "id": "t", "sensitive": False, "text": "new"},
    }
    if sys.platform != "darwin":
        return print("interrupted_move needs macOS: skipped")
    for what, change in changes.items():
        (base / what / "whole").mkdir(parents=True)
        whole = put(base / what / "whole", start)
        old = seen(base / what / "whole")
        results_of(BLOOD, base / what / "whole", [change])
        new = seen(base / what / "whole")
        check(old != new and len(new) == 4, f"{what}: {new}")
        for locked, want in (HIDDEN, old), (SHARED, new):
            side = base / what / Path(locked).stem
            side.mkdir()
            root = put(side, start)
            os.chflags(root / locked, 2)
            check(results_of(BLOOD, side, [change]) == [{"error": True}], f"{what}: saved into a locked file")
            check(seen(side) == want, f"{what} stopped at {locked}: {seen(side)}")
            os.chflags(root / locked, 0)
            if locked == SHARED:
                # The crash after the second file: its new text is there, the private one still has both.
                (root / SHARED).write_bytes(re.sub(rb'("updated_at": ")[^"]*', rb"\g<1>" + OLD.encode(), (whole / SHARED).read_bytes()))
                check(seen(side) == new, f"{what} stopped after {locked}: {seen(side)}")
            results_of(BLOOD, side, [{"op": "delete_snippet", "id": "a"}])
            check(seen(side) == [x for x in want if x[0] != "a"], f"{what}: after another save {seen(side)}")


def one_list_damaged(base):
    for name in SHARED, HIDDEN:
        for number, damage in enumerate([lambda data: data[:-1], lambda data: b"", lambda data: data.replace(b'"name"', b'"nom"')]):
            side = base / f"{Path(name).stem}-{number}"
            side.mkdir()
            root = put(side, lists([plain("a")], [secret("s", "a")]))
            (root / name).write_bytes(damage((root / name).read_bytes()))
            before = files(root)
            (side / "export.json").write_text(json.dumps(EXPORT))
            asked = [{"op": "items"}, {"op": "create_snippet", "name": "x", "text": "x"}, {"op": "update_snippet", "id": "a", "sensitive": True}, {"op": "delete_snippet", "id": "s"}]
            done, results = run(BLOOD, side, asked + [{"op": "import", "path": str(side / "export.json")}])
            check(results == [{"error": True}] * 5 and str(root / name) in done.stderr, f"{name}: {results} {done.stderr}")
            check(files(root) == before, f"{name}: files changed")


def looked_at_during_moves(base):
    root = put(base, lists([plain("a"), plain("s"), plain("b")]))
    others = [base / f"reader{n}" for n in range(3)]
    for side in others:
        side.mkdir()
        (side / "smallcast").symlink_to(root)
    flips = [{"op": "update_snippet", "id": "s", "sensitive": n % 2 == 0} for n in range(150)]
    with ThreadPoolExecutor(4) as pool:
        moving = pool.submit(results_of, BLOOD, base, flips)
        looks = [r for part in pool.map(lambda side: results_of(BLOOD, side, [{"op": "items"}] * 3000), others) for r in part]
        check({"error": True} not in moving.result(), "a save failed")
    orders = {tuple(x["id"] for x in look["snippets"]) for look in looks}
    flags = {x["sensitive"] for look in looks for x in look["snippets"] if x["id"] == "s"}
    check(orders == {("a", "s", "b")} and flags == {True, False}, f"{orders} {flags}")


def last_backup_kept_apart(base):
    root = put(base, {"config.json": CONFIG | {"backup": {"remote": "r", "last_synced_ms": 5, "last_error": "e", "later": [1]}}})
    told = lambda: {k: v for k, v in results_of(BLOOD, base, [{"op": "config"}])[0]["backup"].items() if k.startswith("last")}
    state = root / "backup_state.json"
    check(told() == {"last_synced_ms": 5, "last_error": "e"} and not state.exists(), "the old place is not read")
    results_of(BLOOD, base, [{"op": "set_config", "last_synced_ms": 6}])
    settings = json.loads((root / "config.json").read_text())["backup"]
    check(settings["last_synced_ms"] is None and settings["last_error"] is None and settings["later"] == [1], f"{settings}")
    check(told() == {"last_synced_ms": 6, "last_error": "e"} == json.loads(state.read_text()), f"{told()}")
    before = (root / "config.json").read_bytes()
    results_of(BLOOD, base, [{"op": "set_config", "last_synced_ms": None, "last_error": None}])
    check((root / "config.json").read_bytes() == before and told() == {"last_synced_ms": None, "last_error": None}, "not cleared")
    put(base, {"config.json": CONFIG | {"backup": {"last_synced_ms": 99}}})
    check(told()["last_synced_ms"] is None, "another machine's time was taken")
    state.write_text("{")
    results_of(BLOOD, base, [{"op": "set_config", "last_synced_ms": 7}])
    check(told() == {"last_synced_ms": 7, "last_error": None}, "a damaged one is in the way")


def choices(base):
    root = put(base, {"config.json": CONFIG})
    asked = [{"op": "damaged"}, {"op": "config"}, {"op": "set_config", "remote": "r"}]
    for key, known in ("theme", "blood"), ("language", "es"):
        for saved, want in (None, None), (known, known), ("aurora", "aurora"), (7, None), ({"name": known}, None):
            put(base, {"config.json": CONFIG | ({} if saved is None else {key: saved})})
            damaged, config, changed = results_of(BLOOD, base, asked)
            check(damaged is None and config.get(key) == changed.get(key) == want, f"{key} {saved!r}: {damaged} {config}")
            check(json.loads((root / "config.json").read_text()) == changed and changed["backup"]["remote"] == "r", f"{key} {saved!r}: not saved")


DAMAGE = [
    choices,
    last_backup_kept_apart,
    in_two_files, interrupted_move, one_list_damaged, looked_at_during_moves,
    truncated, empty, missing_required, lone_surrogate, missing_optional, unknown_fields, half_written_temp, read_only,
    killed_mid_write, disk_full, two_writers, cut_event_line, missing_config, rev_at_maximum, append_on_full_disk, unreadable_event_line,
    too_large_setting, import_on_full_disk, import_beside_locked_file, modes, far_dates,
]


def damage(case):
    base = WORK / case.__name__
    base.mkdir()
    try:
        case(base)
    except Mismatch as e:
        return f"{case.__name__}: {e}"
    return None


with ThreadPoolExecutor(os.cpu_count()) as pool:
    failures = [f for f in pool.map(damage, DAMAGE) if f]
    print(f"damage cases: {len(DAMAGE)}, failed: {len(failures)}")
    wrong = [f for f in pool.map(sequence, range(SEEDS)) if f]
    print(f"sequences: {SEEDS}, each run as RRR, BBB, RBR and BRB (R = Rust, B = Blood); mismatches: {len(wrong)}")
for f in (failures + wrong)[:10]:
    print(f[:3000])
if failures or wrong:
    print(f"kept: {WORK}")
    sys.exit(1)
shutil.rmtree(WORK)
