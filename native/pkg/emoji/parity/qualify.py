"""Holds the catalogue and every tone of it against Unicode's emoji-test.txt, and names what it lacks."""
import re

from cases import Script

TONES = "\U0001F3FB\U0001F3FC\U0001F3FD\U0001F3FE\U0001F3FF"


def plain(glyph):
    return "".join(c for c in glyph if c not in TONES).replace("\ufe0f", "")


def check(emoji_test, rows, ours, work, run):
    names = {}
    for line in open(emoji_test, encoding="utf-8"):
        match = re.match(r"([0-9A-F ]+?)\s*;\s*fully-qualified\s*# \S+ E([\d.]+) (.*)", line)
        if match:
            names["".join(chr(int(c, 16)) for c in match[1].split())] = f"E{match[2]} {match[3].strip()}"
    emoji = [r[2] for r in rows if r[0] != "Unicode Symbols"]
    script = Script()
    for glyph in emoji:
        for tone in range(1, 6):
            script.add("toned", glyph, tone)
    path = work / "tones.txt"
    path.write_text(script.text(), encoding="utf-8")
    forms = run([ours, str(path)])
    unqualified = [g for g in emoji if g not in names]
    toned = {emoji[i // 5] for i, f in enumerate(forms) if f != emoji[i // 5]}
    missing_forms = [f for i, f in enumerate(forms) if f != emoji[i // 5] and f not in names]
    print(f"Unicode: {len(emoji)} emoji, {len(unqualified)} not fully qualified; {len(toned)} take a tone, "
          f"{5 * len(toned)} forms, {len(missing_forms)} unknown to Unicode")
    have = {plain(r[2]) for r in rows}
    missing = [n for g, n in names.items() if plain(g) == g.replace("\ufe0f", "") and plain(g) not in have]
    print(f"  not in the catalogue ({len(missing)}): " + "; ".join(missing))
    takes = {plain(g) for g in names if any(c in TONES for c in g)}
    never = sorted(takes & have - {plain(g) for g in toned})
    print(f"  in the catalogue with tones in Unicode but never toned: {len(never)} {never}")
    two = [g for g in names if len({c for c in g if c in TONES}) > 1 and plain(g) in have]
    print(f"  forms of catalogue emoji with two different tones, never made: {len(two)}")
    return len(unqualified) + len(missing_forms)
