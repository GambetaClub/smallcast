"""What Switchblade has no counterpart for: the saved form and a tone for one emoji."""
import json

from cases import NOW, STARTERS, Script

DEFAULTS = {"skin_tone": "default", "tones": {}, "favorites": [], "used": [], "learned": []}
NAMES = ["Always Has Been", "This Is Fine", "Ship It", "Mind Blown"]


def checks(ours, work, run):
    def answers(*commands):
        script = Script()
        for command in commands:
            script.add(*command)
        path = work / "own.txt"
        path.write_text(script.text(), encoding="utf-8")
        return run([ours, str(path)])

    def saved_after(text):
        out = answers(["load", text], ["save"])
        raw = "\n".join(out[1:])
        return out[0], json.loads(raw) if out[0] == "ok" else None

    failed = []

    def expect(what, got, want):
        if got != want:
            failed.append(f"{what}: {got!r} is not {want!r}")

    starters = [{"emoji": e, "name": n} for e, n in zip(STARTERS, NAMES)]
    fresh = dict(DEFAULTS, combos=starters)
    expect("empty object", saved_after("{}"), ("ok", fresh))
    for damaged in ["", "[]", "1", "{", '{"a":1}x', "null"]:
        expect(f"damaged {damaged!r}", saved_after(damaged)[0], "refused")
    for wrong in [1, "x", True, None, {"a": 1}]:
        expect(f"wrong {wrong!r}", saved_after(json.dumps({"skin_tone": wrong, "favorites": wrong if not isinstance(wrong, list) else 1,
               "combos": wrong, "used": wrong, "learned": wrong})), ("ok", fresh))
    expect("wrong tones", saved_after('{"tones":[1]}'), ("ok", fresh))
    expect("no combos kept", saved_after('{"combos":[]}'), ("ok", dict(DEFAULTS, combos=[])))
    unknown = {
        "added": {"deep": [1, 2.5, None, True, "é"]},
        "skin_tone": "dark",
        "tones": {"👍": "light", "👋": "nonsense", "🙏": 3},
        "favorites": ["🚀", "🚀", "nope", 4, "🔥"],
        "combos": [{"emoji": "🔥 🔥", "name": " Fire ", "color": "red"}, {"emoji": "abc", "name": "no"}, {"emoji": "🚀", "name": ""}, 7],
        "used": [{"emoji": "🔥", "rank": 1.5, "seen": 3}, {"emoji": "", "rank": 1}, {"emoji": "🚀"}, {"emoji": "🚀", "rank": "1"}],
        "learned": [{"query": "fi", "emoji": "🔥", "rank": 1790000000.5, "by": "me"}, {"query": "", "emoji": "🔥", "rank": 1}],
    }
    kept = {
        "added": unknown["added"],
        "skin_tone": "dark",
        "tones": {"👍": "light"},
        "favorites": ["🚀", "🔥"],
        "combos": [{"emoji": "🔥🔥", "name": "Fire", "color": "red"}],
        "used": [{"emoji": "🔥", "rank": 1.5, "seen": 3}],
        "learned": [{"query": "fi", "emoji": "🔥", "rank": 1790000000.5, "by": "me"}],
    }
    expect("unknown fields and wrong entries", saved_after(json.dumps(unknown)), ("ok", kept))
    expect("a second trip", saved_after(json.dumps(kept)), ("ok", kept))
    renamed = answers(["load", json.dumps(kept)], ["combo_put", "🔥🔥", "Blaze"], ["save"])
    expect("a rename keeps unknown fields", json.loads("\n".join(renamed[2:]))["combos"], [{"emoji": "🔥🔥", "name": "Blaze", "color": "red"}])

    tones = answers(["reset"], ["tone", 5], ["show_one", "👍"], ["set_tone", "👍", 1], ["show_one", "👍"], ["show_one", "👋"],
                    ["set_tone", "👍", 0], ["show_one", "👍"], ["set_tone", "👫", 2], ["show_one", "👫"], ["set_tone", "👩‍❤️‍👨", 3],
                    ["show_one", "👩‍❤️‍👨"], ["clear_tone", "👍"], ["show_one", "👍"], ["set_tone", "→", 3], ["show_one", "→"])
    expect("a tone for one emoji", [t.strip() for t in tones if t != "ok"],
           ["👍🏿", "👍🏻", "👋🏿", "👍", "👫🏼", "👩🏽‍❤️‍👨🏽", "👍🏿", "→"])

    many = [["reset"]] + [["record", f"g{i}", f"q{i:04}", NOW + i] for i in range(2500)] + [["save"]]
    big = json.loads("\n".join(answers(*many)[2501:]))
    expect("saved history is capped", (len(big["used"]), len(big["learned"])), (1024, 2048))
    expect("and keeps the latest", (big["used"][0]["emoji"], big["learned"][0]["query"]), ("g2499", "q2499"))
    return failed
