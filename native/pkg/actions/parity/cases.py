import itertools, random, sys

rnd = random.Random(11)
K = ["pin", "up", "down", "used", "learned", "alias", "hot"]

def subsets(names):
    for n in range(len(names) + 1):
        yield from itertools.combinations(names, n)

def known():
    for s in subsets(K):
        if ("up" in s or "down" in s) and ("pin" not in s or "learned" in s): continue
        if "learned" in s and "used" not in s: continue
        yield s

KN = list(known())
rows = []
def add(kind, *flags): rows.append((kind, ",".join(flags)))

for k in KN:
    for kind in ["app", "run"]:
        for extra in subsets(["own", "protected"]): add(kind, *extra, *k)
    add("file", *k); add("folder", *k)
    for extra in subsets(["shot", "grid", "list"]):
        if ("grid" in extra and "list" in extra) or (extra and ("up" in k or "down" in k)): continue
        add("picture", *extra, *k)
    add("snippet", *k); add("command", *k); add("command", "label", *k)
    add("quicklink", *k); add("quicklink", "takes", *k)
    add("pane", *k); add("setting", *k)
add("sum"); add("sum", "quote"); add("clipres")
for st in ["", "stack3"]:
    for imp in ["", "imported"]:
        add("noclip", *[x for x in [st, imp] if x])
        for body in [["text"], ["image"], ["image", "textread"], ["link"], ["link", "tracked"], ["link", "body"], ["link", "tracked", "body"]]:
            for extra in subsets(["cpin", "json", "lines", "blank"]):
                if body[0] == "image" and ("json" in extra or "lines" in extra or "blank" in extra and "textread" in body): continue
                if "json" in extra and ("blank" in extra or body[0] == "link"): continue
                if body[0] == "link" and ("blank" in extra or "lines" in extra): continue
                add("clip", *body, *extra, *[x for x in [st, imp] if x])
for s in subsets(["sel", "alias", "hot", "imported"]):
    if "sel" not in s and ("alias" in s or "hot" in s): continue
    add("snippetlist", *s); add("quicklinklist", *s)
for page in ["hot", "unbound", "aliases"]:
    for s in subsets(["alias", "key"]):
        if page == "unbound" and "key" in s: continue
        if page == "hot" and "key" not in s: continue
        if page == "aliases" and "alias" not in s: continue
        add("settingsrow", page, *s)
for s in subsets(["spot", "custom"]): add("summon", *s)

WORDS = ("open hide restart quit force quick look reveal finder copy path name reset ranking pin favorites alias hotkey delete uninstall app "
         "customize root widgets exclude search file paste move trash terminal analyze storage edit snippet quicklink url expanded run command "
         "result setting settings record use double tap entry clear unpinned stack deck plain text trimmed title case upper lower json single line "
         "markdown link body image save ask ai import undo new create clipboard switch grid list view browser tab change configure unpin set "
         "keyboard shortcut kill terminate relaunch minimize preview filename bind nickname rename remove").split()

def queries():
    out = ["", " ", "  copy ", "copy path", "cp", "qr", "fq", "qa", "ql", "rf", "cpn", "oif", "ptc", "sas", "zzzz", "⌘", "é", "…", "open in…", "(n)", "3",
           "in term", "kill", "relaunch", "edit", "keyboard shortcut", "key", "keyb", "configure", "UPPERCASE", "Uppercase", "lowercase", "json", "a b"]
    for w in WORDS:
        out += [w, w[:1], w[:2], w[:3]]
        if len(w) > 3:
            i = rnd.randrange(1, len(w) - 1)
            out += [w[:i] + w[i + 1:], w[:i] + w[i + 1] + w[i] + w[i + 2:], w[0] + w[2:4]]
    for _ in range(1400):
        a, b = rnd.choice(WORDS), rnd.choice(WORDS)
        out.append(rnd.choice([a[:rnd.randint(1, 4)] + " " + b[:rnd.randint(1, 4)], a[0] + b[0], a[0] + b[:3],
                               "".join(c for c in a if rnd.random() < 0.6),
                               "".join(rnd.choice("acdeilmnoprstuy ") for _ in range(rnd.randint(1, 5)))]))
    return list(dict.fromkeys(q for q in out if q and "\t" not in q))

out = [f"L\t{k}\t{f}" for k, f in rows]
Q = queries()
pick = {}
for k, f in rows: pick.setdefault(k, []).append(f)
filtered = []
for k, fs in pick.items():
    chosen = fs if len(fs) <= 4 else [fs[0], fs[-1]] + rnd.sample(fs, 2)
    for f in chosen:
        filtered += [f"F\t{k}\t{f}\t{q}" for q in Q]
out += filtered

keys = ["Up", "Down", "Left", "Right", "Home", "End", "PageUp", "PageDown", "Enter", "Escape", "Backspace", "Tab", "space", ",", "]"] + list("abcdefghijklmnopqrstuvwxyz0123456789")
states = [("app", "pin,used,alias,hot"), ("run", "used"), ("run", "pin,up,down,alias"), ("file", "pin,used,learned"), ("folder", "hot"),
          ("picture", "shot,grid"), ("snippet", "alias,hot"), ("quicklink", "used"), ("quicklink", "takes"), ("command", "pin,up,down"),
          ("sum", ""), ("pane", ""), ("clipres", ""), ("clip", "link,body"), ("clip", "image,textread,stack3"), ("clip", "text,json,lines"),
          ("snippetlist", "sel,alias,hot"), ("quicklinklist", "sel"), ("quicklinklist", "")]
for kind, flags in states:
    for query, sel in [("", 0), ("", 5), ("co", 1)]:
        for key in keys:
            for mods in range(16):
                out.append(f"K\t{kind}\t{flags}\t{query}\t{sel}\t{key}\t{mods}")
    for key in keys:
        for mods in range(16):
            out.append(f"C\t{kind}\t{flags}\t\t0\t{key}\t{mods}")
    for key, mods in [("Backspace", 17), ("Backspace", 21), ("Backspace", 24), ("Enter", 16), ("p", 17)]:
        out.append(f"K\t{kind}\t{flags}\t\t0\t{key}\t{mods}")
        out.append(f"C\t{kind}\t{flags}\t\t0\t{key}\t{mods}")
APPS = ["TextEdit", "OpenCode", "Visual Studio Code", "Xcode", "Preview", "Safari", "iTerm", "Sublime Text", "Nova", "BBEdit", "Code", "CotEditor",
        "Microsoft Word", "Google Chrome", "QuickTime Player", "Pixelmator Pro", "Final Cut Pro", "Activity Monitor", "font-book", "My.App"]
asked = queries()
asked += [a[:n].lower() for a in APPS for n in (1, 2, 4, 30)] + ["".join(w[0] for w in a.split()).lower() for a in APPS]
asked += ["vs co", "st co", "co vi", "go ch", "pro", "app", "textedit.app", "app te"]
picks = list(dict.fromkeys(q.strip() for q in asked))
for _ in range(1500):
    a = rnd.choice(APPS).lower()
    picks.append("".join(c for c in a if rnd.random() < 0.4).strip() or a[:3])
apps = []
for i in range(60):
    names = rnd.sample(APPS, rnd.randint(1, 12))
    default = rnd.choice([-1, 0, len(names) - 1])
    apps.append("|".join(("*" if n == default else "") + x for n, x in enumerate(names)))
out += [f"O\t{apps[i % len(apps)]}\t{q}" for i, q in enumerate(picks)]
for count in ["0", "1", "5", "12"]:
    names = "|".join(APPS[: int(count)])
    for sel in ["0", "3", "20"]:
        for key in keys:
            for mods in range(16):
                out.append(f"P\t{names}\t\t{sel}\t{key}\t{mods}")
for current in ["", "gt", "gt, tt"]:
    for key in keys:
        for mods in range(16):
            out.append(f"A\t{current}\t{key}\t{mods}")
for kind, flags in [("run", "pin,used,alias,hot"), ("quicklink", ""), ("sum", ""), ("clip", "link,body,stack3")]:
    for sel in ["0", "3", "9"]:
        for _ in range(150):
            moves = ",".join(str(rnd.choice([-200, -61, -31, -30, -29, -7, -1, 1, 7, 29, 30, 31, 61, 200])) for _ in range(rnd.randint(1, 8)))
            out.append(f"W\t{kind}\t{flags}\t{sel}\t{moves}")
titles = APPS + ["", "a", "-", "é x", "9 lives", "one two three four five six", "  x  ", "Ü"]
out += [f"E\t{t}" for t in titles]
open(sys.argv[1], "w").write("\n".join(out) + "\n")
print(len(rows), "lists,", len(filtered), "filters,", len(out) - len(rows) - len(filtered), "key presses", file=sys.stderr)
