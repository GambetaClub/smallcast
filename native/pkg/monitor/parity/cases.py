import random
import struct

MB = 1 << 20
SEC = 1_000_000_000
NAMES = ["en0", "en1", "eth0", "wlan0", "lo0", "lo", "utun4", "bridge0", "bond0", "bond", "lobby", "lo-lan", "awdl0", "docker0", "lo:0", "gif0", "stf0", "ap1", "llw0"]


def escaped(text):
    return text.replace("\t", "\\t").replace("\n", "\\n")


class Mac:
    """The counters of a made-up Mac, kept in full. Ours gets them as sc_monitor_system lays them out."""

    def __init__(self, rng):
        self.rng = rng
        self.mono = rng.randrange(SEC, 1000 * SEC)
        near_wrap = rng.random() < 0.3
        self.near_wrap = near_wrap
        self.cores = [[(1 << 32) - rng.randrange(1, 500) if near_wrap else rng.randrange(1 << 20) for _ in range(4)] for _ in range(rng.choice([1, 4, 8, 14]))]
        self.faces = {n: [rng.randrange(1 << 40), rng.randrange(1 << 40)] for n in rng.sample(NAMES, rng.randrange(1, 6))}
        self.total = rng.choice([8, 16, 32, 64]) * 1024 * MB
        self.disk = rng.randrange(1, 2 * 10**12)

    def step(self):
        rng = self.rng
        event = rng.random()
        dt = rng.choice([SEC, SEC, SEC, SEC + rng.randrange(-3 * 10**7, 3 * 10**7), 2 * SEC, 5 * SEC])
        if event < 0.05:
            dt = rng.randrange(6 * SEC, 4000 * SEC)
        elif event < 0.08:
            dt = rng.randrange(0, 50_000_000)
        self.mono += dt
        for core in self.cores:
            for state in range(4):
                core[state] += rng.randrange(0, 100)
        if event > 0.97:
            # A reset from just under 32 bits looks like a wrap: see `known` for that one.
            if not self.near_wrap:
                self.cores = [[0, 0, 0, 0] for _ in self.cores]
            self.faces = {n: [0, 0] for n in self.faces}
        elif event > 0.94 and len(self.cores) > 1:
            self.cores.pop()
        for face in self.faces.values():
            face[0] += rng.choice([0, rng.randrange(10**4), rng.randrange(10**9)])
            face[1] += rng.choice([0, rng.randrange(10**4), rng.randrange(10**8)])
        if rng.random() < 0.1:
            name = rng.choice(NAMES)
            if name in self.faces:
                del self.faces[name]
            else:
                self.faces[name] = [rng.randrange(1 << 40), rng.randrange(1 << 40)]

    def row(self):
        rng = self.rng
        page = 16384
        internal, purgeable, wired, compressed = (rng.randrange(self.total // page // 2) for _ in range(4))
        used = min((max(internal - purgeable, 0) + wired + compressed) * page, self.total)
        level = rng.choice([1, 1, 1, 2, 4])
        battery = rng.random() < 0.8
        charging, charged, on_ac = rng.random() < 0.3, rng.random() < 0.2, rng.random() < 0.5
        now, most = rng.randrange(0, 101), rng.choice([100, 100, 4200])
        now = now * most // 100
        to_full, to_empty = rng.choice([-1, 0, 52, 134]), rng.choice([-1, 45, 600])
        flags = (1 | charging << 1 | charged << 2 | on_ac << 3) if battery else 0
        words = [1, self.mono, page, internal, purgeable, wired, compressed, self.total, level, self.disk // 3, self.disk,
                 flags, now if battery else 0, most if battery else 0, (to_full if battery else -1) % (1 << 64),
                 (to_empty if battery else -1) % (1 << 64), len(self.cores), len(self.faces)]
        blob = struct.pack("<18Q", *words)
        for c in self.cores:
            blob += struct.pack("<4I", *(v % (1 << 32) for v in c))
        for name, (rx, tx) in self.faces.items():
            blob += struct.pack("<16sQQ", name.encode(), rx, tx)

        state, percent, minutes = 0, -1, -1
        if battery:
            state = 2 if charging else 3 if charged else 4 if on_ac else 1
            percent = min(now * 100 // most, 100)
            minutes = to_full if charging else (to_empty if not on_ac else -1)
        text = f"SYSMON_V1\t{self.mono}\n"
        for user, system, idle, nice in self.cores:
            text += f"CORE\t{user + system + nice}\t{user + system + nice + idle}\n"
        text += f"MEM\t{used}\t{self.total}\t0\t{level}\n"
        text += f"DISK\t{self.disk // 3}\t{self.disk}\n"
        text += f"BAT\t{state}\t{percent}\t-1\t-1\t{minutes}\n"
        for name, (rx, tx) in self.faces.items():
            text += f"NET\t{name}\t{rx}\t{tx}\n"
        return f"sample\t{blob.hex()}\t{escaped(text)}"


def systems(rng, sessions):
    out = []
    for i in range(sessions):
        mac = Mac(rng)
        out.append("reset")
        for _ in range(rng.choice([3, 8, 20, 90]) if i else 130):
            out.append(mac.row())
            mac.step()
    return out


def known():
    """Two inputs where ours answers differently on purpose. Switchblade gets what its reader would send: 32-bit ticks summed."""
    out = []
    for first, second in [((1 << 32) - 50, 50), ((1 << 32) - 50, 0)]:
        mac = Mac(random.Random(0))
        mac.cores, mac.faces = [[first, 100, 100, 0]], {}
        out.append("reset")
        out.append(mac.row())
        mac.mono += SEC
        mac.cores = [[second, 100 if second else 0, 200 if second else 0, 0]]
        row = mac.row()
        out.append(row)
    return out


def numbers(rng, count):
    fixed = [0, 1, 9, 10, 512, 999, 1000, 1023, 1024, 99_949, 99_950, 999_999, 1_258_291, 188_416, 21_260_088_115,
             34_359_738_368, 412_400_000_000, 994_662_584_320, 1_200_000_000_000, 10**15, 10**18]
    values = fixed + [rng.randrange(0, 10 ** rng.randrange(1, 19)) for _ in range(count)]
    out = [f"format\t{v}" for v in values]
    out += [f"rate\t{a}\t{b}\t{c}" for a, b, c in
            [(1000, 1_001_000, SEC), (0, 3000, SEC // 2), (900, 100, SEC), (0, 1000, 10**7),
             (0, 18 * 10**18, 3 * SEC // 2), (0, 18_446_744_073_709_551_000, 30 * SEC), (50, 100, SEC), (150, 100, SEC)]]
    for _ in range(count):
        a = rng.randrange(0, 10 ** rng.randrange(1, 19))
        b = a + rng.randrange(-1000, 10 ** rng.randrange(1, 12))
        out.append(f"rate\t{a}\t{max(b, 0)}\t{rng.randrange(1, 10 ** rng.randrange(1, 12))}")
    out += [f"iface\t{n}" for n in NAMES + ["local", "lo12", "lo0:1", "bond12", "bond0:1", "bond-lan", "bond0-desk", "bondi", "utun3", "tun0", "tap1", "wg0", "veth9", "br-1", "virbr0", "ipsec0", "lo2-desk", "en", "x"]]
    return out


def curves(rng, count):
    def series(most, n):
        kind = rng.random()
        if kind < 0.2:
            return [most if i % 2 else 0 for i in range(n)]
        if kind < 0.3:
            return [rng.choice([0, most]) for _ in range(n)]
        if kind < 0.4:
            return [rng.randrange(most + 1)] * n
        if kind < 0.7:
            level, out = rng.randrange(most + 1), []
            for _ in range(n):
                level = min(most, max(0, level + rng.randrange(-most // 20 - 1, most // 20 + 2)))
                out.append(level)
            return out
        return [rng.randrange(most + 1) for _ in range(n)]

    text = lambda v: ",".join(map(str, v))
    out = []
    for i in range(count):
        n = rng.choice([0, 1, 2, 3, 7, 30, 59, 60, 61, 75])
        kind = i % 3
        if kind == 0:
            out.append(f"cpu\t{text(series(rng.choice([50, 200, 300, 1000]), n))}")
        elif kind == 1:
            out.append(f"memory\t{text(series(1000, n))}")
        else:
            out.append(f"network\t{text(series(10 ** rng.randrange(2, 10), n))}\t{text(series(10 ** rng.randrange(2, 9), n))}")
    return out


WORDS = ["node", "Node", "node-helper", "nginx", "Finder", "worker", "vite", "bun", "server", "python3", "opencode", "opencode-cli",
         "OpenCode", "Brave Browser", "Brave Browser Helper (GPU)", "redis-server", "kernel_task", "a b", "Über", "café"]
COMMANDS = ["", "node server.js", "/usr/local/bin/node next dev -p 3000", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            "/Applications/Brave Browser.app/Contents/Frameworks/Brave Browser Helper.app/Contents/MacOS/Brave Browser Helper",
            "/usr/local/bin/node /Applications/Brave Browser.app/Contents/MacOS/Brave Browser", "/usr/bin/python3 -m http.server 8080",
            "/Users/demo/Applications/OpenCode (Desktop).app/Contents/MacOS/opencode-desktop", "nginx: worker process", "/x/.app/Contents/MacOS/x"]
QUERIES = ["", "   ", "node", "NODE", "nginx", "worker", "kill node", "KILL nginx", "kill 400", "kill ", "kill", "200", "400", "server.js",
           "process", "node :3000", "node helper", "node missing", ":3000", " :3000 ", ":30001", ":80", ":8080", ":100", ":0", ":99999",
           ":0000", "port 80", "PORT 8080", "Port\\t3000", "port 0", "port 65536", "port80", "port", "port 3", "brave", "über", "CAFÉ",
           "a", "e r", "opencode", ":4096", "localhost:3000", "app", "12", "1 2"]


def process_list(rng, size):
    own = rng.randrange(2, 100_000)
    seen, out = set(), []
    for _ in range(size):
        pid = rng.choice([0, 1, own, rng.randrange(2, 100_000), rng.randrange(2, 100_000), rng.randrange(2, 100_000), rng.randrange(2, 100_000)])
        while pid in seen:
            pid = rng.randrange(2, 100_000)
        seen.add(pid)
        port = rng.choice([0, 0, 0, 80, 3000, 3000, 30001, 4096, 49374, 8080, rng.randrange(1, 65536)])
        cpu = rng.choice([0, 0, 1, 9, 10, 124, 900, rng.randrange(0, 4000)])
        mem = rng.choice([0, 10, 10, 142, 4096, rng.randrange(0, 30000)])
        out.append((pid, cpu, mem, port, rng.choice(WORDS), rng.choice(COMMANDS)))
    return own, out


def listing(mono, own, rows, cpu_ns):
    blob = struct.pack("<4Q", 1, mono, own, len(rows))
    for pid, cpu, mem, port, name, command in rows:
        n, c = name.encode(), command.encode()
        blob += struct.pack("<IIQQQII", pid, port, cpu_ns(cpu), mem * MB + 5, pid, len(n), len(c)) + n + c
    return blob.hex()


def lists(rng, count):
    out = []
    for i in range(count):
        size = 2200 if i < 2 else 300 if i < 8 else rng.randrange(0, 25)
        own, rows = process_list(rng, size)
        before = listing(SEC, own, rows, lambda cpu: 0)
        now = listing(2 * SEC, own, rows, lambda cpu: cpu * 1_000_000)
        tsv = escaped("".join("\t".join(map(str, row)) + "\n" for row in rows))
        for query in (QUERIES if i < 8 else rng.sample(QUERIES, 4)):
            out.append(f"list\t{before}\t{now}\t{query}\t{rng.choice('01')}\t{tsv}\t{own}")
    return out


def their_tests():
    """The inputs of Switchblade's own tests of these functions."""
    out = ["reset"]
    mac = Mac(random.Random(0))
    for mono, busy, total, rx, tx in [(1, 100, 1000, 10_000, 4000), (2, 600, 2000, 1_010_000, 254_000), (2.01, 900, 2010, 9000, 9000),
                                      (60, 900, 9000, 9000, 9000), (61, 1900, 11000, 11000, 9000)]:
        mac.mono = int(mono * SEC)
        mac.cores = [[busy, 0, total - busy, 0], [busy // 2, 0, total - busy // 2, 0]]
        mac.faces = {"en0": [rx, tx], "lo0": [999_999_999, 999_999_999], "utun4": [rx, tx]}
        out.append(mac.row())
    for rows in [
        [(100, 500, 200, 3000, "node", "node server.js"), (200, 100, 300, 0, "node-helper", "helper"), (300, 40, 50, 80, "nginx", "nginx: worker process"),
         (400, 20, 400, 0, "Finder", "Finder"), (500, 900, 10, 0, "my-node-worker", "worker")],
        [(10, 1, 10, 3000, "alpha", ""), (11, 900, 10, 30001, "beta", ""), (12, 80, 10, 80, "gamma", ""), (13, 70, 10, 0, "delta", "")],
        [(42824, 12, 448, 0, "Brave Browser Helper (Renderer)", COMMANDS[4]), (16328, 0, 417, 0, "Brave Browser", COMMANDS[3]),
         (51066, 0, 349, 0, "Brave Browser Helper (GPU)", COMMANDS[4])],
        [(2910, 44, 480, 4096, "opencode-cli", "opencode-cli serve --service"), (4821, 142, 218, 3000, "node", "node next dev -p 3000"),
         (2913, 8, 220, 49374, "opencode-cli", ""), (3101, 10, 90, 4097, "opencode-cli", ""), (4100, 20, 150, 4096, "node", "")],
        [(30, 50, 100, 0, "a", ""), (10, 50, 100, 0, "b", ""), (20, 50, 100, 0, "c", ""), (40, 60, 1, 0, "d", ""), (60, 50, 300, 0, "e", "")],
    ]:
        before = listing(SEC, 99, rows, lambda cpu: 0)
        now = listing(2 * SEC, 99, rows, lambda cpu: cpu * 1_000_000)
        tsv = escaped("".join("\t".join(map(str, row)) + "\n" for row in rows))
        out += [f"list\t{before}\t{now}\t{query}\t{by}\t{tsv}\t99" for query in QUERIES for by in "01"]
    return out


def flows(rng, count):
    """Keys on the process list: moving, asking before a quit, sorting, searching and leaving."""
    ops = ["down"] * 8 + ["up"] * 4 + ["pagedown"] * 2 + ["pageup", "top", "bottom", "tab", "tab", "copy", "erase", "wait", "refresh", "back", "back", "esc"]
    ops += ["enter"] * 6 + ["force"] * 4 + list("node3 a:w")
    out = []
    for i in range(count):
        _, rows = process_list(rng, rng.choice([1, 2, 6, 9, 10, 11, 14, 40, 300]))
        # With nothing left to list, their test build fills the list with made-up processes.
        rows = [row for row in rows if row[0] > 1] or [(7, 1, 1, 0, "node", "")]
        pressed = []
        for _ in range(rng.choice([10, 30, 80])):
            op = rng.choice(ops)
            pressed += [op] * (rng.choice([2, 3]) if op in ("enter", "force") and rng.random() < 0.4 else 1)
        tsv = escaped("".join("\t".join(map(str, row)) + "\n" for row in rows))
        out.append(f"flow\t{tsv}\t{','.join(pressed)}")
    return out


def everything(seed):
    rng = random.Random(seed)
    return their_tests() + systems(rng, 250) + numbers(rng, 2000) + curves(rng, 1200) + lists(rng, 300) + flows(rng, 600)
