"""Times both programs in turns on answers of the usual size. usage: bench.py OURS THEIRS WORK"""
import json
import statistics
import subprocess
import sys
from pathlib import Path

sys.argv, argv = sys.argv[:1], sys.argv
exec(Path(__file__).with_name("compare.py").read_text().replace("\nmain()\n", "\n"))
ours, theirs, work = argv[1], argv[2], Path(argv[3])

(work / "fiat.json").write_text(json.dumps(fiat()))
(work / "coins.json").write_text(json.dumps(coins()))
whole = forecast()
many = fiat()
many["rates"].update({chr(65 + i // 26 % 26) + chr(65 + i % 26) + "Q": 3.5 for i in range(140)})
day = quote()
day["chart"]["result"][0]["timestamp"] = [1795618800 + i * 300 for i in range(78)]
day["chart"]["result"][0]["indicators"]["quote"][0]["close"] = [100 + i * .1 for i in range(78)]
inputs = [("forecast", json.dumps(whole)), ("quote", json.dumps(day)), ("fiat", json.dumps(many)), ("convert", "10k USD in EUR"), ("convert", "weather in paris"), ("google", json.dumps(google()))]
path = work / "bench.txt"
path.write_text("".join(f"{op} {a.encode().hex()} 00 0 0\n" for op, a in inputs))

times = [[[], []] for _ in inputs]
allocs = [[0, 0] for _ in inputs]
for turn in range(10):
    for side in (0, 1) if turn % 2 == 0 else (1, 0):
        done = subprocess.run([(ours, theirs)[side], str(path), "0", str(work / "fiat.json"), str(work / "coins.json"), "time"], capture_output=True, check=True)
        for line in done.stdout.decode().splitlines():
            i, rest = line.split("\t")
            samples, count = rest.split(" ")
            times[int(i)][side] += [int(x) for x in samples.split(",") if x]
            allocs[int(i)][side] = int(count)
print(f"{'':28}{'middle µs':>20}{'slowest 5% µs':>22}{'allocations':>16}")
print(f"{'':28}{'ours':>10}{'theirs':>10}{'ours':>12}{'theirs':>10}{'ours':>8}{'theirs':>8}")
for (op, a), (o, t), (ao, at) in zip(inputs, times, allocs):
    mid = lambda s: statistics.median(s) / 1000
    slow = lambda s: sorted(s)[int(len(s) * .95)] / 1000
    print(f"{op + ' ' + str(len(a)) + ' B':28}{mid(o):10.2f}{mid(t):10.2f}{slow(o):12.2f}{slow(t):10.2f}{ao:8}{at:8}")
