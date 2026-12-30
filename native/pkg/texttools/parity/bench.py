import base64, json, os, statistics, subprocess, sys

OURS, THEIRS, WORK = sys.argv[1], sys.argv[2], sys.argv[3]
RUNS = int(os.environ.get("RUNS", "7"))

def b64(s): return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")
TOKEN = f"{b64(json.dumps({'alg': 'HS256', 'typ': 'JWT'}))}.{b64(json.dumps({'sub': 'kit', 'exp': 1700010800, 'role': 'admin'}))}.c2ln"

def typed(s): return [s[:i] for i in range(1, len(s) + 1)]

WORDS = [p for w in ["open safari", "settings", "calculator", "new note", "lock screen", "window left half", "quit all apps", "emoji picker", "clipboard history",
                     "terminal", "dictionary ephemeral", "downloads folder", "report 2026", "weather tomorrow", "photos from march", "uninstall"] for p in typed(w)]
ANSWERS = {
    "uuid": ["uuid", "guid"], "password": ["pw", "password"], "b64": ["b64 hello world", "unb64 aGVsbG8gd29ybGQ=", "aGVsbG8gd29ybGQ="],
    "url": ["url a b&c", "https://shop.example.com/items?q=liquid+glass&utm_source=news&fbclid=abc#specs", "https://example.com/?id=7"],
    "jwt": [TOKEN], "cidr": ["10.0.0.0/24", "192.168.100.7/28", "8.8.8.8/32"],
    "cron": ["*/15 * * * *", "0 9 * * 1-5", "0 0 1 */3 *", "30 6 * * 0"],
    "json": ['{"id":7,"name":"blade","ok":true,"tags":["ui","gpu"]}', "[10, 20, 30]", json.dumps({f"key{i}": {"n": i, "s": "value " * 3, "l": [1, 2, 3]} for i in range(40)})],
}
REAL = [a for group in ANSWERS.values() for a in group]
HALF = [p for a in REAL if len(a) < 200 for p in typed(a)[1:-1] if p not in REAL and p not in ("pw", "uuid")] + [a[:-1] for a in REAL if len(a) >= 200]
INSPECT_ONLY = ["1700000000", "2023-11-14T22:13:20Z", "#ff8800", "white on black", "rgb(12, 200, 99)"]
SELECTION = "Release notes: camelCase, HTTPServer and snake_case. Don't forget the Straße café 👨‍👩‍👧.\nSee https://example.com/?utm_source=a&id=2 today."
INLINE = ["upper hello world", "title case the quick fox", "snake case HTTPServerError", "bold italic made up words", "url encode a b&c", "reverse abc", "pretty json {\"a\":1}"]
QUERIES = ["uppercase", "title case", "font", "sel", "upper", "bold", "kebab", "url encode", "strip", "mono", ""]

GROUPS = {
    "answer": {"ordinary words": WORDS, "half-typed answers": HALF, "real answers": REAL},
    "inspect": {"ordinary words": WORDS, "half-typed answers": HALF, "real answers": [a for a in REAL if a not in ("uuid", "guid", "pw", "password", "url a b&c")] + INSPECT_ONLY},
    "inline": {"ordinary words": WORDS, "half-typed answers": [p for a in INLINE for p in typed(a) if len(p) < a.rfind(" ") + 2], "real answers": INLINE},
    "offers": {"ordinary words": WORDS, "half-typed answers": [p for q in QUERIES for p in typed(q)[:-1]], "real answers": QUERIES},
}
GROUPS["names"] = GROUPS["offers"]

def write(path, ops):
    keys = []
    with open(path, "w") as f:
        for op in ops:
            for group, inputs in GROUPS[op].items():
                for q in inputs:
                    f.write(f"{op} {q.encode().hex()} {SELECTION.encode().hex()}\n")
                    keys.append((op, group))
    return keys

def once(binary, path):
    out = subprocess.run([binary, path], capture_output=True, check=True, timeout=600).stdout.decode()
    return {int(a): (int(b), int(c)) for a, b, c in (line.split("\t") for line in out.split("\n") if line)}

def p95(xs): return sorted(xs)[min(len(xs) - 1, int(len(xs) * 0.95))]

all_path, their_path = os.path.join(WORK, "bench.txt"), os.path.join(WORK, "bench-theirs.txt")
keys = write(all_path, ["answer", "inspect", "inline", "offers", "names"])
write(their_path, ["answer", "inspect", "inline", "offers"])
ours, theirs = [], []
for run in range(RUNS):
    pair = [(ours, OURS, all_path), (theirs, THEIRS, their_path)]
    for into, binary, path in (pair if run % 2 == 0 else pair[::-1]):
        into.append(once(binary, path))

def column(results, op, group):
    ids = [i for i, k in enumerate(keys) if k == (op, group)]
    if op == "names" and results is theirs:
        ids = [i for i, k in enumerate(keys) if k == ("offers", group)]
    times = [statistics.median(r[i][0] for r in results) for i in ids]
    allocs = [results[0][i][1] for i in ids]
    mids = [statistics.median(r[i][0] for i in ids) for r in results]
    return statistics.median(times), p95(times), statistics.mean(allocs), len(ids), (min(mids), max(mids)), statistics.mean(times)

print(f"{RUNS} runs a side, alternating. Nanoseconds a call: each input's median over the runs, then across inputs.")
print(f"{'what':8} {'typed':19} {'n':>4} | {'Switchblade: middle':>19} {'slow 5%':>8} {'allocs':>7} | {'ours: middle':>12} {'slow 5%':>8} {'allocs':>7} | {'ratio mid':>9} {'slow':>5} {'mean':>5}")
for op in GROUPS:
    for group in GROUPS[op]:
        a, b = column(theirs, op, group), column(ours, op, group)
        print(f"{op:8} {group:19} {b[3]:4} | {a[0]:19.0f} {a[1]:8.0f} {a[2]:7.1f} | {b[0]:12.0f} {b[1]:8.0f} {b[2]:7.1f} | {a[0]/max(b[0],1):9.1f} {a[1]/max(b[1],1):5.1f} {a[5]/max(b[5],1):5.1f}"
              f"   runs' middle {a[4][0]:.0f}..{a[4][1]:.0f} / {b[4][0]:.0f}..{b[4][1]:.0f}")
