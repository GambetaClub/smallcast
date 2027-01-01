"""python3 job/lint.py <code>: says what is wrong with said/<code>.tsv."""
import re, sys
code = sys.argv[1]
read = lambda f: [l.rstrip("\n").split("\t") for l in open(f, encoding="utf-8") if l.strip()]
keys = [r[0] for r in read("keys/all.tsv")]
rows = read(f"said/{code}.tsv")
bad = [f"not two columns: {r}" for r in rows if len(r) != 2]
said = {r[0]: r[1] for r in rows if len(r) == 2}
if len(said) != len(rows): bad.append("a key stands twice")
bad += [f"missing: {k}" for k in keys if k not in said] + [f"unknown key: {k}" for k in said if k not in keys]
CAPS = "⌘⇧⌥⌃⌫⎋⇥↵↑↓←→✓⚠🔒"
for k, t in said.items():
    w = []
    if not t.strip() or t != t.strip(): w.append("empty or spaces at the ends")
    for name, pat in [("places", r"\{\w+\}"), ("code", r"`[^`]*`"), ("line breaks", r"\\n")]:
        if sorted(re.findall(pat, k)) != sorted(re.findall(pat, t)): w.append(name + " differ")
    if [c for c in sorted(k) if c in CAPS] != [c for c in sorted(t) if c in CAPS]: w.append("symbols differ")
    if "\u00ad" in t or "\u200b" in t: w.append("invisible character")
    for end in ["…", ".", ":", "?"]:
        if k.endswith(end) != t.endswith(end): w.append(f"only one ends with {end}")
    if "..." in t: w.append("three dots instead of …")
    for name in ["smallcast", "Raycast", "SIGTERM", "SIGKILL", "VoiceOver", "JSON", "UTF-8", "UTF-16", "PID"]:
        if (name in k) != (name in t): w.append(name + " lost or added")
    if code == "fr" and re.search(r"[^\s\u00a0\u202f`{][?!;:](\s|$)", t): w.append("French needs U+00A0 before : and U+202F before ? ! ;")
    bad += [f"{x}: {k!r} -> {t!r}" for x in w]
print("\n".join(bad) or f"ok: {len(said)} texts"); sys.exit(bool(bad))
