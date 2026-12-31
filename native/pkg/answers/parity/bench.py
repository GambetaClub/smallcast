import random
import resource
import statistics
import subprocess
import time
from pathlib import Path

from parity import FILES, OURS, THEIRS, WORK, escaped, offset, read_cases
from queries import TYPED

EACH, RUNS, KIND = 300, 5, 400
CONTEXT = ("1795608000", "America/New_York", "12", "mdy", ",")
PASSES = {OURS: 4000, THEIRS: 400}


def mix():
    r = random.Random(1)
    cases, recorded = read_cases()
    answered = [q for (_, q), a in zip(cases, recorded) if a]
    typed = [q[:n] for q in answered for n in range(1, len(q))]
    words = [w for w in Path("/usr/share/dict/words").read_text().split() if w.isascii()]
    plain = [t[:n] for t in TYPED for n in range(1, len(t) + 1)] + r.sample(words, 1000)
    return {"answers": r.sample(answered, KIND), "half typed": r.sample(typed, KIND), "ordinary words": r.sample(plain, KIND)}


def spent(command):
    before, start = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter()
    out = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return out, after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime, time.perf_counter() - start


def main():
    parts = mix()
    queries = [q for part in parts.values() for q in part]
    order = list(range(len(queries)))
    random.Random(2).shuffle(order)
    now, zone, *style = CONTEXT
    files = {OURS: WORK / "bench-ours.tsv", THEIRS: WORK / "bench-theirs.tsv"}
    files[OURS].write_text("".join("\t".join([now, str(FILES / zone), *style, escaped(queries[i])]) + "\n" for i in order))
    files[THEIRS].write_text("".join("\t".join([now, offset(zone, int(now)), "-", *style, escaped(queries[i])]) + "\n" for i in order))
    each = {p: [[] for _ in queries] for p in files}
    allocations, processor, elapsed = {p: [0] * len(queries) for p in files}, {p: [] for p in files}, {p: [] for p in files}
    for run in range(RUNS):
        for program in (OURS, THEIRS) if run % 2 else (THEIRS, OURS):
            for i, line in zip(order, spent([program, files[program], "each", str(EACH)])[0].splitlines()):
                ns, count = line.split("\t")
                each[program][i].append(float(ns))
                allocations[program][i] = int(count)
            _, cpu, wall = spent([program, files[program], "all", str(PASSES[program])])
            _, idle_cpu, idle_wall = spent([program, files[program], "all", "0"])
            processor[program].append((cpu - idle_cpu) / PASSES[program] / len(queries) * 1e9)
            elapsed[program].append((wall - idle_wall) / PASSES[program] / len(queries) * 1e9)
    print(f"{len(queries)} queries, {RUNS} runs of each program in alternating order; ns for one query, median of the runs")
    print(f"{'':16}{'p50':>18}{'p95':>18}{'mean':>18}{'allocations':>18}")
    start = 0
    for name, part in [*parts.items(), ("all", queries)]:
        span = range(len(queries)) if name == "all" else range(start, start := start + len(part))
        cells = []
        for program in files:
            times = sorted(statistics.median(each[program][i]) for i in span)
            cells.append([times[len(times) // 2], times[len(times) * 95 // 100], statistics.mean(times), statistics.mean(allocations[program][i] for i in span)])
        ours, theirs = cells
        for label, row, digits in [("ours", ours, 1), ("Switchblade", theirs, 1), ("times less", [t / o if o else float("inf") for o, t in zip(ours, theirs)], 1)]:
            print(f"{name if label == 'ours' else '':16}{label:12}" + "".join(f"{v:14.{digits}f}" for v in row))
    for label, taken in [("processor time", processor), ("elapsed time", elapsed)]:
        a, b = (statistics.median(taken[p]) for p in files)
        print(f"{label} for one query of the shuffled mix: ours {a:.0f} ns ({min(taken[OURS]):.0f}-{max(taken[OURS]):.0f}), Switchblade {b:.0f} ns ({min(taken[THEIRS]):.0f}-{max(taken[THEIRS]):.0f}), {b / a:.1f} times less")
    silent = [queries[i] for i, line in zip(order, subprocess.run([OURS, files[OURS]], capture_output=True, text=True, check=True).stdout.split("\n")) if not line and allocations[OURS][i]]
    print("queries without an answer that allocate:", silent or "none")


if __name__ == "__main__":
    main()
