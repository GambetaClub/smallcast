import random

NOW = 1_790_000_000
DAY = 86_400
STARTERS = ["🌍👨‍🚀🔫👨‍🚀", "🐶☕🔥", "🚢🐿️", "🤯💥"]

# The queries of Switchblade's emoji tests.
THEIR_QUERIES = [
    "fire", "wrench", "rocket", "100", "eyes", "thumbs up", "pray", "tada", "party", "bug", "sparkle", "brain", "coffee",
    "pizza", "heart", "check", "warning", "skull", "sob", "thinking", "clap", "muscle", "cowboy", "yeehaw", "taco",
    "unicorn", "melting", "ship", "lgtm", "laugh", "wave", "chef", "coder", "egg", "grateful", "🔥", "green heart",
    "fire hot", "fire pizza", "zzzzzz", ":fire", ":FIRE", ":fire:", ":roc", ":thumbs_up", ":thumbs-up", ":thumbsup",
    ":tada", ":", "", "   ", "fi", ":fi", "⌘", "✓", "arrow", "traingle", "thmb", "spkl", "rokt", "cmd", "emdash", "neq",
    "micro", "deg", "bllt", "inf", "arw", ":spkl", ":thmb", ":cmd", "rokcet", "thumsb", "laff", "lauhg", "checkmrk",
    "slow", "emoji", "speed", "exhausted", "loading", "security", "cash", "warn", "celebrate", "sus", "cooked",
    "burnout", "overwhelmed", "cozy", "sarcastic", "unhinged", "dumpster fire", "mind blown", "red flag", "chef kiss",
    "mic drop", "touch grass", "spilling tea", "ship it", "tea", "frog", "qqzzxx", "asdfghjkl", ":-1:", ":-1", "-1",
    ":1:", ":thumbs_down:", ":thumbs-down:", ":--:", ":--", "--", ":emdash:", ":em-dash:", ":thumbs--down:", ":-:",
    "always has been", "always", ":this is fine:", "astronaut", "this is fine", "ship it", "mind", "combo", "привет",
    "日本語", "🦆🔪", "zzqqxx", "#", "*", "(c)", "(r)", "->", "=>", "<=>", "!=", "~", "...", "Å", "å", "É", "é",
    "flag of åland", "⌚", "⌚️", "⌛️", "☝️", "☝", "👍", "👍🏽", "👨‍🤝‍👨", "👬", "men holding hands", "handshake",
]

SKIN_GLYPHS = [
    "👍", "👋", "🙏", "🤝", "💑", "💏", "👫", "👬", "👭", "☝️", "✌️", "✍️", "🖐️", "⛹️", "⛹️‍♂️", "🕵️‍♀️", "🏋️‍♂️",
    "🧑‍💻", "🧑‍🚀", "👨‍⚕️", "👩‍🚒", "🏃‍♂️", "🏃‍♂️‍➡️", "🧑‍🤝‍🧑", "👨‍❤️‍👨", "👩‍❤️‍👨", "👩‍❤️‍👩", "👨‍❤️‍💋‍👨",
    "👩‍❤️‍💋‍👨", "👩‍❤️‍💋‍👩", "👪", "👨‍👩‍👧", "🔥", "🐶", "👍🏽", "👋🏿", "🫱🏻‍🫲🏿", "→", "", "a", "👨‍👨‍👦",
    "🧑‍🧑‍🧒", "👯", "🤼", "👨‍🤝‍👨", "👩‍🤝‍👩", "👩‍🤝‍👨",
]

PIECES = STARTERS + [
    "🌍👨‍🚀🔫👨‍🚀", "  🔥 🚀\t", "1️⃣2️⃣", "always has been", "🔥a", "🔥!", "🔥🔥🔥🔥🔥🔥", "🔥🔥🔥🔥🔥🔥🔥", "", "   ",
    "#️⃣*️⃣🇮🇹👍🏽🏴󠁧󠁢󠁥󠁮󠁧󠁿", "привет", "日本語", "café", "한국어", "مرحبا", "—", "…", "€", "“hi”", "🔥привет", "🇮", "1", "1️",
    "🔥‍a", "🔥‍", "👩‍❤️‍👨", "🇮🇹🇫🇷", "👍🏽🐿️1️⃣", "a b", "#⃣🚀", "🫶👃🫶", "🔥", "🚀", "👍", "⌘", "→", "©️", "©", "🦆🔪",
    "🍕🍍", "👨‍🚀", "‍🔥", "️", "🏽", "🔥🔥", "#", "*⃣",
]


def escape(text):
    return str(text).replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


class Script:
    def __init__(self):
        self.lines = []

    def add(self, *parts):
        self.lines.append("\t".join(escape(p) for p in parts))

    def text(self):
        return "\n".join(self.lines) + "\n"


def mistyped(rng, word):
    if len(word) < 2:
        return word
    i = rng.randrange(len(word) - 1)
    letter = rng.choice("abcdefghijklmnopqrstuvwxyz")
    return rng.choice([
        word[:i] + word[i + 1] + word[i] + word[i + 2:],
        word[:i] + word[i + 1:],
        word[:i] + letter + word[i:],
        word[:i] + letter + word[i + 1:],
        word[:i] + letter + word[i + 1:] + rng.choice("qxz"),
    ])


def generated(rng, rows):
    glyph, name, words, vibes = 0, 1, 2, 3
    row = rng.choice(rows)
    pool = (row[name].lower() + " " + row[words] + " " + row[vibes]).split() or ["x"]
    word = rng.choice(pool)
    kind = rng.randrange(14)
    if kind == 0:
        text = word[:rng.randrange(1, len(word) + 1)]
    elif kind == 1:
        text = row[name].lower()[:rng.randrange(1, len(row[name]) + 1)]
    elif kind == 2:
        text = mistyped(rng, word)
    elif kind == 3:
        text = "".join(c for c in word if rng.random() > 0.35) or word
    elif kind == 4:
        text = " ".join(rng.choice(pool)[:rng.randrange(1, 8)] for _ in range(rng.randrange(2, 4)))
    elif kind == 5:
        text = ":" + rng.choice(["_", "-", ""]).join(row[name].lower().split()[:2]) + rng.choice([":", ""])
    elif kind == 6:
        text = rng.choice(["  ", "", "\t"]) + word.upper() + rng.choice(["  ", "", " "])
    elif kind == 7:
        text = row[name].lower().replace(" ", "")[:rng.randrange(1, 20)]
    elif kind == 8:
        text = row[glyph]
    elif kind == 9:
        start = rng.randrange(len(row[name]))
        text = row[name].lower()[start:start + rng.randrange(1, 7)]
    elif kind == 10:
        text = "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789 -_:.+") for _ in range(rng.randrange(1, 6)))
    elif kind == 11:
        text = rng.choice(pool) + rng.choice([" ", "-", "_", "--", " -", "- "]) + rng.choice(pool)
    elif kind == 12:
        text = mistyped(rng, mistyped(rng, word))
    else:
        text = row[name]
    return text


def searches(seed, rows, count):
    rng = random.Random(seed)
    script = Script()
    script.add("reset")
    script.add("names")
    for query in THEIR_QUERIES:
        for limit in (200, 10, 1):
            script.add("search", query, NOW, limit)
        script.add("grid", query, NOW)
        script.add("shortcode", query)
    for limit in (0, 5, 3000):
        for query in ("", ":", "a", "fire"):
            script.add("search", query, NOW, limit)
    for letter in "abcdefghijklmnopqrstuvwxyz0123456789-_+.:#*":
        script.add("search", letter, NOW, 200)
    for _ in range(count):
        script.add("search", generated(rng, rows), NOW, rng.choice([200, 200, 200, 10, 2000]))
    for _ in range(300):
        query = generated(rng, rows)
        script.add("shortcode", query)
        script.add("shortcode", ":" + query)
    return script


def sessions(seed, rows, count, steps):
    rng = random.Random(seed)
    script = Script()
    for session in range(count):
        script.add("reset")
        now = NOW
        popular = [rng.choice(rows) for _ in range(12)]
        glyphs = [r[0] for r in popular] + SKIN_GLYPHS[:12] + STARTERS
        queries = ["fi", "fire", ":fi", "a", "th", "thumbs up", "ship", "love", "x"]
        queries += [r[1].lower()[:rng.randrange(1, 9)] for r in popular]
        combos = list(STARTERS)
        for _ in range(steps):
            now += rng.choice([0, 1, 7, 60, 3600, DAY, 3 * DAY, 11 * DAY, 45 * DAY]) if rng.random() < 0.6 else 1
            glyph = rng.choice(glyphs + combos)
            kind = rng.randrange(20)
            if rng.random() < 0.05:
                script.add("reload")
            if kind < 6:
                script.add("record", glyph, rng.choice(queries + ["", "F", "  Fire  ", "x" * 40, ":fire:"]), now)
            elif kind < 10:
                query = rng.choice(queries + [generated(rng, rows), "", "", "  ", ":"])
                script.add("grid", query, now)
                script.add("search", query, now, rng.choice([200, 3, 2000]))
            elif kind == 10:
                odd = rng.choice(["👍🏽", "👍🏿", "👩🏽‍🚀", "#⃣", "⌚️", "a", "nope", "🔥🔥", "  → ", "", "#", "🔥\n"])
                script.add("fav_add", rng.choice([glyph, glyph, odd]))
            elif kind == 11:
                script.add(rng.choice(["fav_toggle", "fav_remove", "is_fav"]), rng.choice(glyphs + ["👍🏽", "👍"]))
                script.add("fav_toggle", glyph)
            elif kind == 12:
                run = rng.choice(PIECES)
                script.add("combo_put", run, rng.choice(["Duck Hunt", "  Liftoff ", "this is fine", "Fire", "é Ünï", "", "  "]) + rng.choice(["", " 2"]))
                combos.append(run.replace(" ", "").replace("\t", ""))
            elif kind == 13:
                script.add("combo_remove", rng.choice(combos))
            elif kind == 14:
                script.add("verdict", rng.choice(combos + ["🔥🔥"]), rng.choice(["always HAS been", "Always Has Been", "always has been", "  Double Fire ", "   ", "ship it"]))
            elif kind == 15:
                script.add("draft_append", rng.choice(PIECES + [glyph]))
                script.add("draft_can", rng.choice(PIECES))
            elif kind == 16:
                script.add(rng.choice(["draft_pop", "draft_pop", "draft_clear", "draft_start"]))
            elif kind == 17:
                script.add("draft_remove", rng.randrange(8))
            elif kind == 18:
                script.add("tone", rng.randrange(8))
                script.add("shown")
            else:
                script.add("record", glyph, rng.choice(queries), now)
                script.add("record", glyph, rng.choice(queries), now)
        for query in ["", "fi", "a", "fire", "th", ":love:", "ship it"]:
            script.add("grid", query, now)
    return script


def parts(seed):
    rng = random.Random(seed)
    script = Script()
    script.add("reset")
    for glyph in SKIN_GLYPHS:
        for tone in range(7):
            script.add("toned", glyph, tone)
    for text in PIECES:
        for command in ("run", "clusters", "draft_can"):
            script.add(command, text)
    for _ in range(1500):
        text = "".join(rng.choice(PIECES + ["‍", "️", "🏻", "a", " "]) for _ in range(rng.randrange(1, 5)))
        script.add("run", text)
        script.add("clusters", text)
    for draft in ["", "Always\tHas Been", "abcdefghijklmnopqrstuvwxyz" * 2, "é" * 30, "🔥" * 20, "a\x7fb"]:
        for text in ["", "x\ny", "🚀🚀🚀", "ü" * 40]:
            script.add("name_append", draft, text)
    for count in range(0, 30):
        for favorites in range(0, min(count, 20) + 2):
            for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0), (0, 4), (0, -4), (50, 0), (-50, 0), (1, 1), (0, 99)]:
                for at in {0, count // 2, max(count - 1, 0), count + 3, rng.randrange(count + 1)}:
                    script.add("move", at, count, favorites, dx, dy)
    return script
