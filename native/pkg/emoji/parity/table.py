import pathlib
import re
import sys

sys.dont_write_bytecode = True

from reference import dump_theirs

CATEGORIES = ["Smileys", "Gestures", "Hearts", "Nature", "Food", "Travel", "Objects", "Symbols", "Unicode Symbols"]
VARIATION = "\ufe0f"
BUCKETS = 128
CHARS = 41
LETTERS = "abcdefghijklmnopqrstuvwxyz0123456789"
TOP = 200


def qualified(path):
    found = set()
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        match = re.match(r"([0-9A-F ]+?)\s*;\s*fully-qualified", line)
        if match:
            found.add("".join(chr(int(c, 16)) for c in match[1].split()))
    return found


def fixed(rows, emoji):
    out, respelled, dropped = [], [], []
    for row in rows:
        category, glyph = row[0], row[2]
        if category != "Unicode Symbols" and glyph not in emoji:
            plain = glyph.replace(VARIATION, "")
            if plain in emoji:
                respelled.append((glyph, plain))
                row = row[:2] + [plain] + row[3:]
            else:
                dropped.append(glyph)
                continue
        out.append(row)
    return out, respelled, dropped


def mask(text):
    bits = 0
    for byte in text.encode():
        char = chr(byte)
        if "a" <= char <= "z":
            bits |= 1 << (byte - ord("a"))
        elif "0" <= char <= "9":
            bits |= 1 << (26 + byte - ord("0"))
        elif char in "_-./\\ ":
            bits |= 1 << {"_": 36, "-": 37, ".": 38, "/": 39, "\\": 39, " ": 40}[char]
    return bits


def capitals(name, lower):
    a, b = name.encode(), lower.encode()
    assert len(a) == len(b) <= 64, name
    bits = 0
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            assert y - x == 32, name
            bits |= 1 << i
    return bits


def joined(text):
    return "".join(c for c in text if c not in " -_")


def bigrams(text):
    data = text.encode()
    return {(a * 31 + b) & (BUCKETS - 1) for a, b in zip(data, data[1:])}


def name_score(name, term):
    at = name.find(term)
    if at < 0:
        return 0
    if at == 0:
        return 10000 if name == term else 6000 - min(len(name), 200)
    while at >= 0:
        if name[at - 1] in b" -":
            return 4000 - min(at * 4, 200)
        at = name.find(term, at + 1)
    return 2400 - min(name.find(term) * 4, 200)


def word_score(words, term):
    at, best = words.find(term), 0
    while at >= 0:
        best = max(best, 800)
        if at == 0 or words[at - 1] == 32:
            after = at + len(term)
            if after == len(words) or words[after] == 32:
                return 1800
            best = 1400
        at = words.find(term, at + 1)
    return best


def alone(name, words, vibes, curated, term):
    compact = joined(name)
    score = 10000 if compact == term else 0
    name, words, vibes, term_bytes = name.encode(), words.encode(), vibes.encode(), term.encode()
    score = score or name_score(name, term_bytes) or word_score(words, term_bytes)
    score = score or (440 if word_score(vibes, term_bytes) == 1800 else 0)
    if not score and compact.startswith(term):
        score = 6000 - min(len(name), 200)
    return score + 350 if score and curated else score


def columns(sets, count):
    words = (len(sets) + 63) // 64
    out = [0] * (count * words)
    for item, members in enumerate(sets):
        for member in members:
            out[member * words + item // 64] |= 1 << (item % 64)
    return out


def generate(rows):
    text = bytearray()
    index = []
    glyphs, chars, pairs = [], [], []
    for category, curated, glyph, name, lower, _compact, words, vibes in rows:
        assert '"#' not in glyph + lower + words + vibes
        at = len(text)
        g, n, k, v = (s.encode() for s in (glyph, lower, words, vibes))
        shared = words == lower or words.startswith(lower + " ")
        text += g + n + (k[len(n):] if shared else k) + v + b"\n"
        assert at < 1 << 24 and len(g) < 64 and len(n) <= 64 and len(k) < 256 and len(v) < 256
        place = (at | len(g) << 24 | len(n) << 30 | len(k) << 37 | len(v) << 45
                 | CATEGORIES.index(category) << 53 | int(curated) << 57 | int(shared) << 58)
        index.append((place, capitals(name, lower)))
        glyphs.append(g)
        held = mask(lower) | mask(words) | mask(vibes)
        chars.append([bit for bit in range(CHARS) if held >> bit & 1])
        pairs.append(bigrams(lower) | bigrams(joined(lower)) | bigrams(words) | bigrams(vibes) if BUCKETS else set())
    text += b" " * 8
    order = sorted(range(len(glyphs)), key=lambda i: glyphs[i])
    assert len(set(glyphs)) == len(glyphs)

    tops = []
    for letter in LETTERS:
        scored = [(alone(r[4], r[6], r[7], r[1] == "1", letter), i) for i, r in enumerate(rows)]
        best = [i for _, i in sorted((-s, i) for s, i in scored if s)[:TOP]]
        tops += best + [0xffff] * (TOP - len(best))

    def numbers(values, per_line, form):
        cells = [form % v for v in values]
        return "\n".join("    " + ", ".join(cells[i:i + per_line]) + "," for i in range(0, len(cells), per_line))

    return "\n".join([
        "// Generated by parity/table.py from the catalogue of Switchblade at 63addd1 (MIT).",
        "namespace emoji",
        "",
        f"pub const BUILTIN: u64 = {len(index)}",
        f"priv const COLUMN: u64 = {(len(index) + 63) // 64}",
        f"priv const BUCKETS: u64 = {BUCKETS}",
        "",
        f'priv const TEXT: str = r#"{text.decode()}"#',
        "",
        f"priv const ROWS: [u64; {len(index) * 2}] = [",
        numbers([w for row in index for w in row], 6, "0x%x"),
        "]",
        "",
        "// For each letter, digit and mark, then for each pair of neighbouring letters hashed, one bit for each emoji that holds it.",
        f"priv const CHARS: [u64; {CHARS * ((len(index) + 63) // 64)}] = [",
        numbers(columns(chars, CHARS), 6, "0x%x"),
        "]",
        "",
        f"priv const BIGRAMS: [u64; {max(BUCKETS, 1) * ((len(index) + 63) // 64)}] = [",
        numbers(columns(pairs, max(BUCKETS, 1)), 6, "0x%x"),
        "]",
        "",
        "// The best emoji for one typed letter or digit, a to z then 0 to 9.",
        f"priv const TOPS: [u16; {len(tops)}] = [",
        numbers(tops, 16, "%d"),
        "]",
        "",
        f"priv const BY_GLYPH: [u16; {len(order)}] = [",
        numbers(order, 16, "%d"),
        "]",
        "",
    ])


if __name__ == "__main__":
    # python3 table.py SWITCHBLADE BLOOD28 EMOJI_TEST EMPTY_WORK_FOLDER
    repo, blood28, emoji_test, work = sys.argv[1:5]
    rows, respelled, dropped = fixed(dump_theirs(repo, blood28, work), qualified(emoji_test))
    out = pathlib.Path(__file__).resolve().parent.parent / "data.blood"
    out.write_text(generate(rows), encoding="utf-8")
    print(f"{len(rows)} entries, {len(respelled)} respelled, {len(dropped)} dropped {dropped}")
