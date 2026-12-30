"""Feeds this Linux machine's live counters to Switchblade's Linux parser and to ours, beside `top`."""
import pathlib
import re
import struct
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import cases
import compare


def snapshot():
    return (time.monotonic_ns(), open("/proc/stat").read(), open("/proc/meminfo").read(), open("/proc/net/dev").read())


def both(mono, stat, meminfo, netdev):
    cores = []
    text = f"SYSMON_LINUX_V1\t{mono}\n"
    for line in stat.splitlines():
        if re.match(r"cpu\d", line):
            text += f"STAT\t{line}\n"
            user, nice, system, idle, iowait, irq, softirq, steal = map(int, line.split()[1:9])
            cores.append((user, system + irq + softirq + steal, idle + iowait, nice))
    kb = {line.split()[0][:-1]: int(line.split()[1]) for line in meminfo.splitlines()}
    text += "".join(f"MEMINFO\t{line}\n" for line in meminfo.splitlines())
    faces = []
    for line in netdev.splitlines():
        text += f"NETDEV\t{line}\n"
        if ":" in line:
            name, figures = line.split(":", 1)
            faces.append((name.strip(), int(figures.split()[0]), int(figures.split()[8])))
    # Ours takes the counters as the Mac gives them: used memory is all in one of its terms.
    words = [1, mono, 1024, kb["MemTotal"] - kb["MemAvailable"], 0, 0, 0, kb["MemTotal"] * 1024, 1, 0, 0, 0, 0, 0, 0, 0, len(cores), len(faces)]
    blob = struct.pack("<18Q", *words) + b"".join(struct.pack("<4I", *(v % (1 << 32) for v in c)) for c in cores)
    blob += b"".join(struct.pack("<16sQQ", n.encode(), rx, tx) for n, rx, tx in faces)
    return f"sample\t{blob.hex()}\t{cases.escaped(text)}"


def figures(line):
    """CPU, memory and network of a summary line, without the pressure, which Linux and macOS find differently."""
    cpu, memory, _, _, network = line.split("\\n")[:5]
    return f"{cpu} | {memory.split(' (')[0]} | {network.split('|')[0]}", line[line.index("|cpu "):]


def main():
    work = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.gettempdir() + "/monitor-parity")
    work.mkdir(parents=True, exist_ok=True)
    samples = 16
    load = [subprocess.Popen(["timeout", str(seconds), "sh", "-c", "while :; do :; done"]) for seconds in (6, 11)]
    top = subprocess.Popen(["top", "-b", "-d", "1", "-n", str(samples)], stdout=subprocess.PIPE, text=True, env={"LC_ALL": "C", "COLUMNS": "200"})
    # A snapshot as each screen of top arrives, so that both measure the same second.
    taken, shown = [], ""
    for line in top.stdout:
        shown += line
        if line.startswith("%Cpu"):
            taken.append(snapshot())
    top.wait()
    for process in load:
        process.wait()
    rows = ["reset"] + [both(*s) for s in taken]
    theirs = compare.Theirs(work).evaluate(rows)[: samples]
    mine = compare.ours(work, compare.build(work, HERE.parents[2]), rows)[: samples]
    wrong = sum(figures(a) != figures(b) for a, b in zip(theirs, mine))

    # top's first screen is the average since boot.
    idle = [(float(i), float(w)) for i, w in re.findall(r"%Cpu\(s\):.*?([\d.]+) id,\s+([\d.]+) wa", shown)][1:]
    total = [float(t) for t in re.findall(r"KiB Mem :\s*([\d.]+) total", shown)] or [float(t) * 1024 for t in re.findall(r"MiB Mem :\s*([\d.]+) total", shown)]
    print("second  ours   top    difference")
    gaps = []
    for i, ((i_, w), line) in enumerate(zip(idle, mine[1:]), 1):
        ours_cpu = float(line.split("CPU: ")[1].split("%")[0])
        gaps.append(abs(ours_cpu - (100 - i_ - w)))
        print(f"{i:6}  {ours_cpu:5.1f}  {100 - i_ - w:5.1f}  {ours_cpu - (100 - i_ - w):+5.1f}")
    last = dict(line.split()[:2] for line in taken[-1][2].splitlines())
    print(f"mean gap to top {sum(gaps) / len(gaps):.1f} points, largest {max(gaps):.1f}")
    print(f"memory total: /proc/meminfo {int(last['MemTotal:']) / 1048576:.1f} GB, top {total[-1] / 1048576:.1f} GB, ours {mine[-1].split(' of ')[1].split(' (')[0]}")
    print(f"ours last: {figures(mine[-1])[0]}")
    print(f"{samples} snapshots against Switchblade's Linux path, different: {wrong}")
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
