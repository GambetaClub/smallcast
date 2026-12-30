import collections, sys

cases, theirs, ours = (open(p).read().split("\n") for p in sys.argv[1:4])
QUICKLINK_FILE = ("Edit quicklinks.tsv", "Edit quicklinks.json")

def same(case, t, o):
    what = case.split("\t")
    if what[0] in ("O", "E"):
        return t == o
    if what[0] == "P":
        if o == "run:none" or (t == "run:none" and o.startswith("open")):
            return True
        if o.startswith("pass"):
            # Passed on: ⌘Q to the app, the rest to the filter field.
            return t == "quit" or t == "open " + o[5:] or what[4] in ("Backspace", "v", "space")
        return t == o
    if what[0] == "A":
        if o != "pass":
            return t == o or (what[2] == "Backspace" and t == "stay")
        return t in ("stay", "quit")
    if what[0] == "L":
        return t.replace(*QUICKLINK_FILE) == o
    if what[0] == "F":
        # Their file is quicklinks.tsv and ours quicklinks.json, so what finds it differs.
        without = lambda line: [a for a in line.split("~") if a and a not in QUICKLINK_FILE]
        return without(t) == without(o)
    # A chord they send for a row whose menu has no such action: nothing is there to run.
    if t.startswith("run:?"):
        unlisted[t[5:], what[1]] += 1
        return o in ("closed", "none") or o.startswith(("open ", "pass "))
    if what[0] == "C":
        # Their list screens also take a chord with more modifiers held than it names.
        if o == "none" and t.startswith("run:") and what[1] in ("clip", "snippetlist", "quicklinklist") and len(what[5]) == 1 and int(what[6]) & 1 and int(what[6]) > 3 - (what[5] in "oy"):
            loose[what[1], what[5]] += 1
            return True
        # Return, and Return with a modifier no action has, run the row itself, which the list does.
        # So do ⌘1 to ⌘9.
        primary = o == "none" and (what[5] == "Enter" or (what[5].isdigit() and what[6] == "1"))
        # ⇥ is how their list focuses a quicklink's search, without going through an action.
        focus = what[5] == "Tab" and o == "run:Focus Search"
        return t == o or (o == "none" and not t.startswith("run:")) or primary or focus
    if t.replace(*QUICKLINK_FILE) == o:
        return True
    if not o.startswith("pass "):
        return False
    # Passed on: to the app's own shortcuts, or to the query field, which then does the editing.
    if t in ("quit", "hide", "mode"):
        return True
    unchanged = "open " + o[5:]
    edits = what[5] == "Backspace" or what[5] in ("a", "v")
    return t == unchanged or (edits and t.startswith("open "))

assert len(theirs) == len(ours) == len(cases)
unlisted = collections.Counter()
loose = collections.Counter()
count, different = collections.Counter(), collections.defaultdict(list)
for case, t, o in zip(cases, theirs, ours):
    if not case: continue
    kind = case[0]
    count[kind] += 1
    if not same(case, t, o): different[kind].append((case, t, o))
for kind, name in [("L", "lists"), ("F", "filtered"), ("K", "keys, menu open"), ("C", "keys, menu closed"),
                   ("O", "Open In filter"), ("P", "Open In keys"), ("A", "alias editor keys"), ("E", "alias examples")]:
    print(f"{name}: {count[kind]} cases, {len(different[kind])} differ")
    seen = collections.Counter()
    for case, t, o in different[kind]:
        f = case.split("\t")
        group = (f[1], f[-2], f[-1]) if kind in "KCPA" else (f[1],)
        seen[group] += 1
    for case, t, o in different[kind][: int(sys.argv[4]) if len(sys.argv) > 4 else 8]:
        print("   ", case.replace("\t", " | "), "\n      theirs", t[:600], "\n      ours  ", o[:600])
    examples = {}
    for case, t, o in different[kind]:
        f = case.split("\t")
        examples.setdefault((f[1], f[-2], f[-1]) if kind in "KCPA" else (f[1],), (t, o))
    for group, (t, o) in examples.items():
        print("   ", group, "theirs", t[:90], "| ours", o[:90], f"({seen[group]})")
print("their lists also fire with extra modifiers:", sum(loose.values()), sorted(loose))
print("sent without a row in the menu:", sorted(unlisted.items()))
sys.exit(1 if any(different.values()) else 0)
