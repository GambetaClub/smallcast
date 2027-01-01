import sys
notes = {}
for f in sys.argv[2:]:
    for line in open(f, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line or line.startswith("# ") or line == "#": continue
        key, *rest = line.split("\t")
        for n in [r for r in rest if r.strip()]:
            if n not in notes.setdefault(key, []): notes[key].append(n)
        notes.setdefault(key, [])
with open(sys.argv[1], "w", encoding="utf-8") as out:
    for key in sorted(notes, key=lambda k: k.encode()): out.write(key + "\t" + " || ".join(notes[key]) + "\n")
print(len(notes), "keys")
