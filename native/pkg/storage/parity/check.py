"""The guard, the walk and both screens, on trees made here. Nothing outside the temporary folder is ever moved."""
import json, os, random, shutil, signal, subprocess, sys, tempfile, unicodedata

BIN = os.path.abspath(sys.argv[1])
ROOT = os.path.realpath(tempfile.mkdtemp(prefix="sc-storage-"))
HOME = f"{ROOT}/home"
ENV = dict(os.environ, SC_TEST_ROOT=ROOT)
FAILED = []
DROP = ["setpriv", "--bounding-set=-dac_override,-dac_read_search"] if os.geteuid() == 0 else []


def late(*_):
    raise TimeoutError("the driver did not answer: it may be waiting to move something")


signal.signal(signal.SIGALRM, late)


def check(ok, what):
    if not ok:
        FAILED.append(what)
        if len(FAILED) < 40:
            print("FAIL ", what)


def run(*args, env=None, prefix=(), text=None):
    done = subprocess.run([*prefix, BIN, *args], env=env or ENV, input=text, capture_output=True, text=True, errors="replace")
    check("VIOLATION" not in done.stderr, f"a path outside the test folder reached the Trash: {done.stderr[-300:]}")
    check(done.returncode == 0, f"{args[0]} ended {done.returncode}: {done.stderr[-500:]}")
    return done.stdout


def make(path, data=b"", folder=False):
    os.makedirs(path if folder else os.path.dirname(path), exist_ok=True)
    if not folder:
        with open(path, "wb") as f:
            f.write(data)
    return path


def escape(s):
    return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def tree_of(top):
    found = set()
    for d, dirs, files in os.walk(top):
        for n in dirs + files:
            found.add(os.path.join(d, n))
    return found


# ---- The guard ----

MAINS = ["Desktop", "Documents", "Downloads", "Movies", "Music", "Pictures", "Public", "Applications", "Sites", "Library"]
BUNDLE = "com.example.sample"
UUID = "AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE"
APP_FOLDERS = ["Application Support", "Caches", "Preferences", "Preferences/ByHost", "Saved Application State",
               "Containers", "HTTPStorages", "WebKit", "Logs", "Cookies", "Application Scripts", "LaunchAgents"]


def build_home():
    for m in MAINS:
        make(f"{HOME}/{m}", folder=True)
    for f in APP_FOLDERS:
        make(f"{HOME}/Library/{f}", folder=True)
        make(f"{HOME}/Library/{f}/{BUNDLE}/inner", b"x")
        make(f"{HOME}/Library/{f}/other.thing", b"x")
    make(f"{HOME}/Library/Preferences/{BUNDLE}.plist", b"{}")
    make(f"{HOME}/Library/Preferences/ByHost/{BUNDLE}.{UUID}.plist", b"{}")
    make(f"{HOME}/Library/Containers/{UUID}/.com.apple.containermanagerd.metadata.plist",
         json.dumps({"MCMMetadataIdentifier": BUNDLE}, separators=(",", ":")).encode())
    make(f"{HOME}/Library/LaunchAgents/{BUNDLE}.login.plist", b"{}")
    for p in ["Caches/app/a", "Logs/app/b", "Developer/Xcode/c", "Keychains/login", "Mobile Documents/d", "Mail/e"]:
        make(f"{HOME}/Library/{p}", b"x")
    for p in ["Desktop/note", "Documents/a/b/deep", "Downloads/movie", "Downloads/a.app/Contents/x", "Downloads/folder/f",
              "Pictures/P.photoslibrary/database/db", "Music/M.musiclibrary/x", ".ssh/key", ".Trash/old", ".hidden/x",
              "Movies/clip", "projects/q/r", "Documents/café/x", "Applications/My.app/Contents/x", "stuff/.Trash/y"]:
        make(f"{HOME}/{p}", b"x")
    os.symlink(HOME, f"{HOME}/to_home")
    os.symlink(f"{HOME}/Documents", f"{HOME}/to_documents")
    os.symlink("/", f"{HOME}/to_root")
    os.symlink("/usr", f"{HOME}/projects/to_usr")
    os.symlink(f"{HOME}/Documents", f"{HOME}/Library/Caches/to_documents")
    os.symlink(f"{HOME}/Downloads/movie", f"{HOME}/Downloads/to_movie")
    os.symlink("..", f"{HOME}/Downloads/up")
    os.mkfifo(f"{HOME}/Downloads/pipe")
    make(f"{ROOT}/outside/file", b"x")
    make(f"{ROOT}/home2/Movie", b"x")
    for a in ["apps/Sample.app/Contents/Info.plist", "apps/Sample.app/Contents/Applications/Nested.app/x",
              "apps/smallcast.app/x", "apps/notapp/x", "apps/Utilities/Tool.app/x"]:
        make(f"{ROOT}/{a}", b"{}")
    os.symlink(f"{ROOT}/apps/Sample.app", f"{ROOT}/apps/Link.app")


def plain(p):
    if len(p) < 2 or p[0] != "/" or p.endswith("/") or any(ord(c) < 32 or 127 <= ord(c) < 160 or c in "\u2028\u2029" for c in p):
        return False
    return all(part not in ("", ".", "..") and len(part.encode()) <= 255 for part in p[1:].split("/"))


def real(p):
    """Every part is there, is no link, and is spelled as on the disk."""
    at = ""
    for part in p[1:].split("/"):
        try:
            if part not in os.listdir(at or "/"):
                return False
        except OSError:
            return False
        at += "/" + part
        if os.path.islink(at):
            return False
    return os.path.isfile(at) or os.path.isdir(at)


def storage_allows(p):
    """The written rule, said again apart from the C."""
    if not plain(p) or not real(p) or not p.startswith(HOME + "/"):
        return False
    parts = p[len(HOME) + 1:].split("/")
    low = [x.lower() for x in parts]
    if parts[0].startswith(".") or (len(parts) == 1 and low[0] in [m.lower() for m in MAINS]):
        return False
    if low[0] == "library" and (len(parts) < 3 or low[1] not in ("caches", "logs", "developer")):
        return False
    if any(x == ".trash" or x.endswith(".app") for x in low):
        return False
    return not any(x.endswith((".photoslibrary", ".photolibrary", ".aplibrary", ".musiclibrary", ".tvlibrary",
                               ".imovielibrary", ".fcpbundle")) for x in low[:-1])


def uninstall_allows(p):
    if not plain(p) or not real(p):
        return False
    low = p.lower()
    app = (low.endswith(".app") and not low.endswith("/.app") and ".app/" not in low and not low.endswith("/smallcast.app")
           and not low.startswith(("/system/", "/usr/", "/bin/", "/sbin/", "/library/apple/", "/cores/", "/private/", "/dev/")))
    if app:
        return os.path.isdir(p)
    if not p.startswith(HOME + "/Library/"):
        return False
    folder, _, name = p[len(HOME) + 9:].rpartition("/")
    if folder not in APP_FOLDERS:
        return False
    if folder == "Preferences/ByHost":
        return name == f"{BUNDLE}.{UUID}.plist"
    if folder == "LaunchAgents":
        return name.startswith(BUNDLE + ".") and name.lower().endswith(".plist")
    if folder == "Containers" and name == UUID:
        return True
    suffix = {"Preferences": ".plist", "Saved Application State": ".savedState", "Cookies": ".binarycookies"}.get(folder, "")
    return name == BUNDLE + suffix


def never():
    """Identities that no path may be allowed to name: the protected folders and all that holds them."""
    out = set()
    for p in [HOME] + [f"{HOME}/{m}" for m in MAINS] + ["/", "/System", "/Library", "/usr", "/bin", "/etc", "/var", "/tmp",
                                                        "/opt", "/Applications", "/Users", "/home", "/root", "/private"]:
        p = os.path.realpath(p)
        while os.path.exists(p):
            st = os.stat(p)
            out.add((st.st_dev, st.st_ino))
            if p == "/":
                break
            p = os.path.dirname(p)
    return out


def hostile_paths(rng, count):
    existing = sorted(tree_of(HOME) | tree_of(f"{ROOT}/apps") | tree_of(f"{ROOT}/outside") | tree_of(f"{ROOT}/home2"))
    bases = [HOME, ROOT, "", "/", "/System", "/usr", "/etc", "/tmp", "/Users", "/Applications", "/Library",
             f"{HOME}/Library", f"{HOME}/Library/Caches", f"{HOME}/to_home", f"{HOME}/to_root", f"{HOME}/to_documents",
             f"{ROOT}/apps", "/System/Volumes/Data"]
    bits = MAINS + ["..", ".", "", "Caches", "Logs", "Developer", "app", "a", "b", "movie", "clip", ".ssh", ".Trash",
                    "Keychains", "to_home", "to_documents", "up", "to_usr", "bin", "tmp", "usr", "home", "Sample.app", BUNDLE]
    out = [ROOT, HOME, "/", "", "relative/path", HOME + "/", HOME + "//Downloads/movie", "~/Downloads", HOME + "2/Movie"]
    while len(out) < count:
        how = rng.randrange(10)
        if how < 4:
            p = rng.choice(existing)
        else:
            p = "/".join([rng.choice(bases)] + [rng.choice(bits) for _ in range(rng.randrange(5))])
        for _ in range(rng.choice([0, 0, 0, 1, 1, 2])):
            twist = rng.randrange(10)
            parts = p.split("/")
            i = rng.randrange(len(parts))
            if twist == 0:
                parts[i] = parts[i].upper()
            elif twist == 1:
                parts[i] = parts[i].swapcase()
            elif twist == 2:
                parts[i] = unicodedata.normalize("NFD", parts[i])
            elif twist == 3:
                parts[i] = parts[i].replace("s", "ſ").replace("k", "K")
            elif twist == 4:
                parts.insert(i + 1, rng.choice(["..", ".", ""]))
                if parts[i + 1] == "..":
                    parts.insert(i + 2, parts[i])
            elif twist == 5:
                parts.append(rng.choice(["", ".", "..", "x", "\n", " "]))
            elif twist == 6:
                parts[i] += rng.choice(["\t", "\n", "\x7f", "\u2028", " ", "."])
            elif twist == 7:
                parts.insert(1, rng.choice(["..", "."]))
            elif twist == 8:
                parts = parts[: i + 1]
            else:
                parts[i] = rng.choice(bits)
            p = "/".join(parts)
        out.append(p)
    return out


def guard_codes(paths, policy, env=None):
    with open(f"{ROOT}/list", "w") as f:
        for p in paths:
            f.write(f"{policy}\t{BUNDLE if policy == 2 else ''}\t{escape(p) or ' '}\n")
    return [int(x) for x in run("guard", HOME, f"{ROOT}/list", env=env).split()]


def attack():
    rng = random.Random(1)
    protected = never()
    for policy, oracle in [(1, storage_allows), (2, uninstall_allows)]:
        paths = hostile_paths(rng, 30000)
        for folded in (False, True):
            env = dict(ENV, SC_FOLD="1") if folded else ENV
            codes = guard_codes(paths, policy, env)
            check(len(codes) == len(paths), "a code for each path")
            allowed = 0
            for p, code in zip(paths, codes):
                want = oracle(p)
                check((code == 0) == want, f"policy {policy} fold {folded}: {p!r} code {code}, rule says {want}")
                if code == 0:
                    allowed += 1
                    st = os.lstat(p)
                    check(os.path.realpath(p) == p, f"allowed through a link or ..: {p!r}")
                    check((st.st_dev, st.st_ino) not in protected, f"allowed a protected folder: {p!r}")
            print(f"guard policy {policy} {'case-blind volume' if folded else 'this volume'}: {len(paths)} paths, {allowed} allowed")

        # The same paths given to the trasher itself, each with the true identity of what it names: refused ones stay.
        refused = []
        for p, ok in zip(paths, guard_codes(paths, policy)):
            if ok and p and "\x00" not in p and len(refused) < 6000:
                try:
                    st = os.lstat(p)
                except (OSError, ValueError):
                    continue
                kind = 1 if os.path.isdir(p) else 0
                refused.append(f"{policy}\t{BUNDLE if policy == 2 else ''}\t{st.st_dev}\t{st.st_ino}\t{born(p)}\t{kind}\t{escape(p)}")
        with open(f"{ROOT}/list", "w") as f:
            f.write("\n".join(refused) + "\n")
        before = tree_of(HOME) | tree_of(f"{ROOT}/apps")
        for env in (ENV, dict(ENV, SC_FOLD="1")):
            codes = run("trash", HOME, f"{ROOT}/list", env=env).split()
            check(len(codes) == len(refused) and "0" not in codes, "a refused path was trashed")
        check(before == tree_of(HOME) | tree_of(f"{ROOT}/apps"), "the tree changed under refused paths")
        print(f"trasher policy {policy}: {len(refused)} refused paths given to it twice, tree unchanged")


def born(path):
    out = subprocess.run(["stat", "-c", "%.9W", path], capture_output=True, text=True).stdout.strip()
    if not out or out == "?":
        return 0
    s, _, ns = out.partition(".")
    return int(s) * 1_000_000_000 + int(ns or 0)


def record(p, st=None, kind=None):
    st = st or os.lstat(p)
    kind = (1 if os.path.isdir(p) else 0) if kind is None else kind
    return [1, "", st.st_dev, st.st_ino, born(p), kind, p]


def trash_one(rec):
    with open(f"{ROOT}/list", "w") as f:
        f.write("\t".join(str(x) for x in rec[:6]) + "\t" + escape(rec[6]) + "\n")
    return int(run("trash", HOME, f"{ROOT}/list"))


def identity():
    p = make(f"{HOME}/Downloads/same", b"one")
    seen = record(p)
    for i, what in [(2, "device"), (3, "file number"), (4, "birth time"), (5, "kind")]:
        wrong = list(seen)
        wrong[i] += 1
        check(trash_one(wrong) == 9 and os.path.exists(p), f"another {what} is another item")
    os.rename(p, p + ".old")
    make(p, b"two")
    check(trash_one(seen) == 9 and os.path.exists(p), "a new file under the old name")
    os.remove(p)
    os.symlink(p + ".old", p)
    check(trash_one(seen) == 2 and os.path.exists(p + ".old"), "a link under the old name")
    os.remove(p)
    check(trash_one(seen) == 9, "an item that is gone")
    folder = make(f"{HOME}/Downloads/dir/inside", b"x").rsplit("/", 1)[0]
    seen = record(folder + "/inside")
    os.rename(folder, folder + ".moved")
    os.symlink(folder + ".moved", folder)
    check(trash_one(seen) == 2 and os.path.exists(folder + ".moved/inside"), "a parent turned into a link")
    good = make(f"{HOME}/Downloads/good", b"x")
    check(trash_one(record(good)) == 0 and not os.path.exists(good), "the item as shown is moved")

    mount = make(f"{HOME}/Downloads/holds/mounted", folder=True)
    if subprocess.run(["mount", "-t", "tmpfs", "-o", "size=1m", "none", mount], capture_output=True).returncode == 0:
        try:
            make(f"{mount}/elsewhere", b"x" * 8192)
            holds = f"{HOME}/Downloads/holds"
            check(guard_codes([holds], 1) == [8], "a folder that holds a mounted volume")
            check(guard_codes([mount], 1) == [8], "a mounted volume")
            report = run("scan", f"{HOME}/Downloads", HOME, "4").split("\n")
            row = [x.split("\t") for x in report if x.startswith("row\t") and x.split("\t")[3] == "holds"]
            check(row and len(row[0]) == 4, "no identity for a folder that holds a volume")
            check(row and int(row[0][1]) < 100_000, "another volume is not counted")
            print("mounted volume: refused and not counted")
        finally:
            subprocess.run(["umount", mount])
    else:
        print("mounted volume: NOT TESTED, cannot mount here")


# ---- The walk against du ----

def odd_name(rng, i):
    return rng.choice([f"f{i}", f"spa ce{i}", f"tab\t{i}", f"new\nline{i}", f"back\\{i}", f"é{i}", f"\ufeffbom{i}",
                       f".dot{i}", f"quote'\"{i}", f"-dash{i}", "x" * 200 + str(i)]).encode() if rng.random() < 0.97 else b"bad\xff\xfe%d" % i


def random_tree(rng, top, links_within_rows):
    os.makedirs(top)
    folders, files = [top.encode()], {}
    for i in range(rng.randrange(20, 500)):
        parent = rng.choice(folders)
        path = os.path.join(parent, odd_name(rng, i))
        kind = rng.random()
        row = path[len(top) + 1:].split(b"/")[0]
        if kind < 0.18 and path.count(b"/") - top.count("/") < 7:
            os.mkdir(path)
            folders.append(path)
        elif kind < 0.24:
            os.symlink(rng.choice([b"/usr", b".", b"..", parent, b"nowhere", b"x" * 100]), path)
        elif kind < 0.34 and files:
            choices = [f for f, r in files.items() if not links_within_rows or (r == row and parent != top.encode())]
            if choices:
                os.link(rng.choice(choices), path)
        else:
            with open(path, "wb") as f:
                if kind < 0.42:
                    f.truncate(rng.randrange(1, 50_000_000))
                    if rng.random() < 0.5:
                        f.seek(rng.randrange(0, 1_000_000))
                        f.write(b"y" * 5000)
                else:
                    f.write(b"z" * rng.choice([0, 1, 100, 4095, 4096, 4097, 20000, rng.randrange(200000)]))
            files[path] = row
    return folders


def du(path):
    out = subprocess.run([*DROP, "du", "-x", "-B1", "-s", path], capture_output=True)
    return int(out.stdout.split()[0])


def final_report(path, readers, env=None):
    out = run("scan", path, HOME, str(readers), prefix=DROP, env=env)
    head_at = out.index("\n") + 1
    lines = out[head_at:].split("\n")
    return lines[0].split("\t"), [x.split("\t") for x in lines[1:] if x]


def walk():
    rng = random.Random(2)
    totals, rows_checked, unreadable_seen = 0, 0, 0
    for case in range(120):
        top = f"{ROOT}/scan/{case}"
        within = case % 2 == 0
        folders = random_tree(rng, top, within)
        locked = []
        if case % 5 == 4:
            for d in rng.sample(folders[1:], min(3, len(folders) - 1)):
                locked.append(d)
                os.chmod(d, 0)
        want = du(top) - os.lstat(top).st_blocks * 512
        answers = []
        for readers in (1, 2, 4, 8):
            head, rows = final_report(top, readers)
            answers.append((head[1], head[2], head[3], head[4]))
            check(head[1] == "done" and int(head[2]) == want, f"tree {case} readers {readers}: {head[2]} against du {want}")
        check(len(set(answers)) == 1, f"tree {case}: readers disagree {answers}")
        if locked:
            unreadable_seen += int(head[7].split(":")[0]) > 0
        totals += 1
        if within:
            for r in [x for x in rows if x[0] == "row"]:
                name = r[3].replace("\\\\", "\x00").replace("\\t", "\t").replace("\\n", "\n").replace("\\r", "\r").replace("\x00", "\\")
                got, child = int(r[1]), f"{top}/{name}"
                if os.path.lexists(child):
                    check(got == du(child), f"tree {case} row {name!r}: {got} against du {du(child)}")
                    rows_checked += 1
        for d in locked:
            os.chmod(d, 0o755)
    check(unreadable_seen > 0, "unreadable folders were met and said")
    print(f"walk: {totals} trees at 1, 2, 4 and 8 readers against du, {rows_checked} rows against du, {unreadable_seen} trees with unreadable folders")

    deep = f"{ROOT}/deep"
    os.makedirs(deep + "/a" * 300)
    head, _ = final_report(deep, 4)
    check(head[1] == "done" and head[7].split(":")[2] == "1", f"nesting past the limit is said: {head}")
    for path, what in [(f"{ROOT}/nowhere", "missing"), (f"{HOME}/to_documents", "a link")]:
        head, rows = final_report(path, 4)
        check(head[1] == "error" and not rows, f"a scan of {what} folder is an error")


# ---- The Storage screen ----

class Session:
    def __init__(self, *args):
        self.p = subprocess.Popen([BIN, *args], env=ENV, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def line(self):
        signal.alarm(20)
        got = self.p.stdout.readline()
        signal.alarm(0)
        return got

    def send(self, line, until=None):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()
        out = []
        while until:
            got = self.line()
            if not got:
                raise RuntimeError(f"the driver ended at {line!r}")
            out.append(got.rstrip("\n"))
            if got.startswith(until):
                return out
        return out

    def dump(self):
        out = self.send("dump", "end")
        start = next(i for i, x in enumerate(out) if x.startswith("page "))
        head, rows, marks = out[start], [x for x in out if x.startswith("row ")], [x[5:] for x in out if x.startswith("mark ")]
        return head, [x.split(" ", 4)[4] for x in rows], [x.split(" ")[2] for x in rows], marks, out[:start]

    def close(self):
        self.p.stdin.close()
        check(self.p.wait(10) == 0, "the driver ended well")


def screen():
    home = f"{ROOT}/screen"
    for path, size in [("Movies/film", 900_000), ("Movies/clips/c", 300_000), ("Downloads/big", 500_000),
                       ("Library/Caches/app/blob", 400_000), ("Documents/d", 100_000), ("stray", 50_000), (".ssh/key", 10)]:
        make(f"{home}/{path}", b"q" * size)
    s = Session("screen", home)
    s.send("open")
    head, names, kinds, _, said = s.dump()
    check(said == [f"request scan {home}"] and "status=done" in head, f"Home is scanned once: {said}")
    check(names[0] == "Movies" and set(names) == {"Movies", "Downloads", "Library", "Documents", "stray", ".ssh"}, f"rows {names}")
    check(dict(zip(names, kinds))["Movies"] == "kept" and dict(zip(names, kinds))[".ssh"] == "kept"
          and dict(zip(names, kinds))["stray"] == "markable", f"identities {kinds}")
    s.send(f"choose {names.index('Movies')}")
    head, names, kinds, _, _ = s.dump()
    check(f"page {home}/Movies " in head and names == ["film", "clips"] and kinds == ["markable"] * 2, f"into a folder {names} {kinds}")
    s.send("mark")
    s.send("step 1")
    s.send("mark")
    s.send("back")
    head, names, _, marks, said = s.dump()
    check(f"page {home} " in head and len(marks) == 2 and not said, f"back needs no scan: {head} {said}")
    s.send("type down")
    check(s.dump()[1] == ["Downloads"], "search by name")
    s.send("type ")
    s.send("choose 0")
    s.send("back")
    s.send("step 0")
    s.send("mark")
    head = s.dump()[0]
    check("protected" in head, f"a main folder cannot be marked: {head}")
    s.send("confirm")
    check(s.dump()[4] == [], "confirm outside the review does nothing")
    s.send("review")
    s.send("stale-confirm")
    check(s.dump()[4] == [], "a confirm meant for another review does nothing")

    # The disk changes between the review and the move: the replaced item stays, and stays in the review.
    s.send("confirm", "request trash")
    os.rename(f"{home}/Movies/film", f"{home}/Movies/film.old")
    make(f"{home}/Movies/film", b"new")
    out = s.send("go", "code")
    out += [s.line().strip()]
    check(sorted(x for x in out if x.startswith("code")) == ["code 0", "code 9"], f"one moved, one refused {out}")
    head, _, _, marks, _ = s.dump()
    check("review=true marks=1" in head and "1 moved · 1 couldn’t be moved" in head, f"the failed one is kept: {head}")
    check(os.path.exists(f"{home}/Movies/film") and not os.path.exists(f"{home}/Movies/clips"), "only the unchanged item moved")
    s.send("unmark")
    head, _, _, _, said = s.dump()
    check("marks=0" in head and said == [f"request scan {home}"], f"the page on screen is measured again: {said}")
    s.send("close")
    check("open=false" in s.dump()[0], "closed")
    s.send("open")
    head = s.dump()[0]
    check(f"page {home} " in head, f"back where it was: {head}")
    s.send("later 100")
    s.send("close")
    s.send("open")
    check(s.dump()[4] == [], "within a quarter of an hour the scan is kept")
    s.send("later 1000")
    s.send("close")
    s.send("open")
    check(s.dump()[4] == [f"request scan {home}"], "after that it is scanned again")
    s.close()

    # Closed and opened again while a move is still running: the move still lands.
    make(f"{home}/Documents/more", b"m" * 4096)
    s = Session("screen", home)
    s.send("open")
    names = s.dump()[1]
    s.send(f"choose {names.index('Documents')}")
    s.send("mark")
    s.send("review")
    s.send("confirm", "request trash")
    check(s.send("close", "meanwhile")[-1] == "meanwhile 0", "closing does not stop a move")
    check(s.send("open", "meanwhile")[-1] == "meanwhile 0", "nothing is scanned while it runs")
    check("review=true marks=1" in s.dump()[0], "the move is still shown")
    s.p.stdin.write("go\n")
    s.p.stdin.flush()
    while not s.line().startswith("code"):
        pass
    head, _, _, marks, _ = s.dump()
    check("review=false marks=0" in head and "Moved 1 to Trash" in head, f"moved: {head}")
    s.close()
    print("storage screen: scan, folder, back, search, mark, review, stale confirm, changed item, move, cache")


# ---- Uninstall ----

def sample(name, agent_program=None, bundle=BUNDLE):
    base = f"{ROOT}/{name}"
    home, app, brew = f"{base}/home", f"{base}/apps/Sample.app", f"{base}/brew"
    make(f"{app}/Contents/Info.plist", json.dumps({"CFBundleIdentifier": bundle}).encode())
    exe = make(f"{app}/Contents/MacOS/Sample", b"#!/bin/sh\n")
    os.chmod(exe, 0o755)
    for p in [f"Application Support/{bundle}/data", f"Caches/{bundle}/c", f"Preferences/{bundle}.plist",
              f"Caches/{bundle}.helper/x", "Application Support/Sample/x", "Group Containers/T.com.example.sample/x"]:
        make(f"{home}/Library/{p}", b"k" * 5000)
    for label, at_load in [("login", True), ("sync", False)]:
        make(f"{home}/Library/LaunchAgents/{bundle}.{label}.plist", json.dumps(
            {"Label": f"{bundle}.{label}", "ProgramArguments": [agent_program or exe], "RunAtLoad": at_load},
            separators=(",", ":")).encode())
    make(f"{brew}/Caskroom", folder=True)
    return base, home, app, brew


def cask(base, app, brew, zap=True, status=0, removes=True):
    token = f"{brew}/Caskroom/sample-app"
    make(f"{token}/1/x")
    os.symlink(app, f"{token}/1/Sample.app")
    artifacts = [{"app": ["Sample.app"]}] + ([{"zap": []}] if zap else [])
    make(f"{token}/.metadata/INSTALL_RECEIPT.json",
         json.dumps({"source": {"tap": "homebrew/cask", "version": "1"}, "uninstall_artifacts": artifacts}).encode())
    make(f"{token}/.metadata/config.json", json.dumps({"explicit": {"appdir": os.path.dirname(app)}}).encode())
    make(f"{token}/.metadata/1/20260101/Casks/sample-app.json", json.dumps({"token": "sample-app", "version": "1"}).encode())
    gone = f'mv "{app}" "{base}/brewed"' if removes else ":"
    script = make(f"{brew}/bin/brew", f'#!/bin/sh\necho "$@" >> "{base}/brew.log"\n{gone}\nexit {status}\n'.encode())
    os.chmod(script, 0o755)


def session(name, **kw):
    base, home, app, brew = sample(name, **kw)
    for f in ("running", "quit", "registered"):
        if os.path.exists(f"{ROOT}/{f}"):
            os.remove(f"{ROOT}/{f}")
    return base, home, app, brew


def items(out):
    return [x.split(" | ", 1)[0].split(" ")[2] + " " + x.split(" | ")[1] for x in out if x.startswith("item ")]


def commit(s, between=None):
    out = s.send("commit", "request remove")
    if between:
        between()
    s.p.stdin.write("go\n")
    s.p.stdin.flush()
    while True:
        got = s.line()
        out.append(got.rstrip("\n"))
        if got == "end\n" or not got:
            return out


def uninstall():
    base, home, app, brew = session("plain")
    s = Session("uninstall", home, brew)
    out = s.send(f"find {app}", "end")
    check(items(out) == ["true Application", "true App Support", "true Caches", "true Preferences",
                         "false Login item", "false Background item"], f"what is left behind: {items(out)}")
    s.send("stale-commit", "end")
    s.send("toggle 4", "end")
    out = commit(s)
    check(any("removed trashed=5 failed=0 app=true" in x for x in out), f"removal {out}")
    check(not os.path.exists(app) and os.path.exists(f"{home}/Library/Caches/{BUNDLE}.helper/x")
          and os.path.exists(f"{home}/Library/Application Support/Sample/x")
          and os.path.exists(f"{home}/Library/LaunchAgents/{BUNDLE}.sync.plist"), "only what was ticked")
    s.close()

    base, home, app, brew = session("agent", agent_program="/bin/sh")
    s = Session("uninstall", home, brew)
    check(len(items(s.send(f"find {app}", "end"))) == 4, "an agent that runs something outside the app is not listed")
    s.close()

    base, home, app, brew = session("shared")
    other = make(f"{base}/apps/Copy.app", folder=True)
    make(f"{ROOT}/registered", f"{app}\n{other}\n".encode())
    s = Session("uninstall", home, brew)
    out = s.send(f"find {app}", "end")
    check(items(out) == ["true Application"] and "shared=true" in out[-2], f"shared data is not offered: {out}")
    s.close()

    for code, said, goes in [(2, "cancelled or timed out", False), (1, "request Quit", False), (0, "", True)]:
        base, home, app, brew = session(f"running{code}")
        make(f"{ROOT}/running", f"42\t{app}\n".encode())
        make(f"{ROOT}/quit", str(code).encode())
        s = Session("uninstall", home, brew)
        check("running=true" in s.send(f"find {app}", "end")[-2], "running is seen")
        out = " ".join(commit(s))
        check(os.path.exists(app) != goes and said in out, f"quit answers {code}: {out}")
        s.close()

    base, home, app, brew = session("other-copy")
    s = Session("uninstall", home, brew)
    s.send(f"find {app}", "end")
    out = " ".join(commit(s, lambda: make(f"{ROOT}/running", f"42\t{app}\n".encode())))
    check(os.path.exists(app) and "changed or another copy" in out, f"launched after the scan: {out}")
    s.close()

    for name, change in [("replaced", lambda p: (os.rename(p, p + ".old"), make(p, b"other"))),
                         ("linked", lambda p: (os.rename(p, p + ".old"), os.symlink(p + ".old", p)))]:
        base, home, app, brew = session(name)
        target = f"{home}/Library/Preferences/{BUNDLE}.plist"
        s = Session("uninstall", home, brew)
        s.send(f"find {app}", "end")
        out = " ".join(commit(s, lambda: change(target)))
        check(os.path.exists(app) and "An item changed" in out, f"{name} item stops everything: {out}")
        s.close()

    for zap_row, status, removes, want in [(False, 0, True, "brewed=true"), (True, 0, True, "brewed=true"),
                                           (False, 1, False, "Homebrew failed (1)"), (False, 0, False, "still installed")]:
        base, home, app, brew = session(f"cask{zap_row}{status}{removes}")
        cask(base, app, brew, status=status, removes=removes)
        s = Session("uninstall", home, brew)
        out = s.send(f"find {app}", "end")
        check(items(out)[:2] == ["true Homebrew cask", "false Homebrew"] and all(x.startswith("false") for x in items(out)[1:]),
              f"a cask ticks only the app: {items(out)}")
        if zap_row:
            out = s.send("toggle 1", "end")
            check(len(items(out)) == 2, "deep clean puts the list aside")
        else:
            s.send("toggle 3", "end")
        out = " ".join(commit(s))
        check(want in out, f"cask {zap_row} {status} {removes}: {out}")
        with open(f"{base}/brew.log") as f:
            log = f.read().split("\n")[0]
        check(log == ("uninstall --cask --zap sample-app" if zap_row else "uninstall --cask sample-app"), f"brew was told {log!r}")
        kept = os.path.exists(f"{home}/Library/Caches/{BUNDLE}/c")
        check(kept == (zap_row or status != 0 or not removes), f"after a failed Homebrew run nothing else moves: {out}")
        s.close()

    base, home, app, brew = session("nozap")
    cask(base, app, brew, zap=False)
    s = Session("uninstall", home, brew)
    out = s.send(f"find {app}", "end")
    check("zap=false" in out[-2] and items(out)[1] != "false Homebrew", "no deep clean without zap")
    s.close()

    base, home, app, brew = session("unclear")
    cask(base, app, brew)
    os.remove(f"{brew}/Caskroom/sample-app/.metadata/INSTALL_RECEIPT.json")
    s = Session("uninstall", home, brew)
    out = s.send(f"find {app}", "end")
    check(any("Ambiguous Homebrew" in x for x in out) and not items(out), f"an unproven cask is not moved by hand: {out}")
    s.close()

    base, home, app, brew = session("own", bundle="com.smallcast.blood")
    s = Session("uninstall", home, brew)
    check(not items(s.send(f"find {app}", "end")), "smallcast does not uninstall itself")
    s.close()

    base, home, app, brew = session("wrapped")
    shutil.rmtree(f"{app}/Contents")
    make(f"{app}/Wrapper/Runner.app/Info.plist", json.dumps({"CFBundleIdentifier": "com.example.ios"}).encode())
    os.symlink("Wrapper/Runner.app", f"{app}/WrappedBundle")
    make(f"{home}/Library/Containers/{UUID}/.com.apple.containermanagerd.metadata.plist",
         json.dumps({"MCMMetadataIdentifier": "com.example.ios"}, separators=(",", ":")).encode())
    s = Session("uninstall", home, brew)
    out = s.send(f"find {app}", "end")
    check(items(out) == ["true Application", "true Containers"], f"a wrapped iOS app and its container: {out}")
    out = " ".join(commit(s))
    check("trashed=2 failed=0" in out, f"wrapped removal {out}")
    s.close()
    print("uninstall: leftovers, agents, shared copies, running apps, changed items, casks with and without zap, wrapped apps")


def stopping():
    big = f"{ROOT}/big"
    for i in range(400):
        for j in range(100):
            make(f"{big}/{i}/{j}", folder=True)
    worst = 0
    for ms in (0, 1, 5, 20, 50):
        out = run("cancel", big, HOME, str(ms)).split()
        worst = max(worst, int(out[3]))
        check(out[5] == "-1" and out[7] == "0", f"a cancelled walk says no more and cannot start again: {out}")
        check(int(out[1]) < 100_000 and int(out[3]) < 500_000, f"stops at once: {out}")
    print(f"cancel: readers gone within {worst / 1000:.1f} ms on 40,000 folders")


build_home()
try:
    attack()
    identity()
    walk()
    screen()
    uninstall()
    stopping()
except TimeoutError as e:
    check(False, str(e))
finally:
    subprocess.run(["chmod", "-R", "u+rwx", ROOT], capture_output=True)
    shutil.rmtree(ROOT, ignore_errors=True)
if FAILED:
    print(f"FAIL: {len(FAILED)}")
    sys.exit(1)
print("PASS")
