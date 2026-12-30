#!/usr/bin/env python3
"""Puts the rows and words that smallcast showed into a copy of Switchblade, so both draw the same text."""
import json
import pathlib
import sys

KINDS = {"Command": "Command", "Skill": "Command", "App": "App", "Snippet": "Snippet", "Sensitive": "Snippet",
         "Quicklink": "Quicklink", "Clipboard": "Clipboard", "Calc": "Calc", "Folder": "Entry", "File": "Entry",
         "Pdf": "Entry", "Image": "Entry"}
SYMBOLS = {"Command": "command", "Skill": "sparkles"}
ROOT_SCREENS = ["first", "selected-top", "sum", "empty", "files"]


def quoted(text):
    out = []
    for c in text:
        if c in '"\\':
            out.append("\\" + c)
        elif c == "$":
            out.append("$$")
        elif c == "\n":
            out.append("\\n")
        elif c == "\t":
            out.append("\\t")
        elif ord(c) < 32:
            out.append(" ")
        else:
            out.append(c)
    return '"' + "".join(out) + '"'


def row(at, r):
    mark = r["mark"].removeprefix("Mark.")
    kind = KINDS[mark]
    fields = {"title": r["title"], "subtitle": r["subtitle"], "kind_label": r["badge"], "copy_text": r["path"] or r["title"],
              "uri_key": f"ref:{at}", "sf_symbol": SYMBOLS.get(mark, "")}
    if kind == "Calc":
        fields["title"] = r["title"].removeprefix("= ")
        fields["answer_from"] = r["subtitle"].split(" — ")[0]
        fields["subtitle"] = ""
    body = ", ".join(f"{name}: {quoted(value)}" for name, value in fields.items())
    return f"DisplayRow {{ kind: DisplayRowKind.{kind}, {body} }}"


def caps(keys):
    """One cap for each key of a chord, as every footer of Switchblade has it."""
    if "/" in keys:
        return [keys]
    held = len(keys) - len(keys.lstrip("⌃⌥⇧⌘"))
    return [*keys[:held], keys[held:]]


def hint(h, primary):
    keys = ", ".join(quoted(key) for key in caps(h["keys"]))
    return f"FooterHint {{ label: {quoted(h['label'])}, keys: [{keys}], primary: {str(primary).lower()} }}"


def module(screens):
    rows, footers = [], []
    for name in ROOT_SCREENS:
        s = screens[name]
        query = quoted(s["query"])
        listed = ",\n            ".join(row(i, r) for i, r in enumerate(s["rows"]))
        rows.append(f"    if query == {query} {{\n        return .Some([\n            {listed}\n        ])\n    }}")
        hints = s["left"] + s["right"]
        listed = ", ".join(hint(h, i == 0) for i, h in enumerate(hints))
        footers.append(f"    if query == {query} {{ return .Some([{listed}]) }}")
    clips = []
    for at, r in enumerate(reversed(screens["clipboard"]["rows"])):
        age = len(screens["clipboard"]["rows"]) - at
        clips.append(f"    let _ = clip_record_text(mut h, {quoted(r['title'])}, now_s - {age * 420})")
    nl = "\n"
    return f"""namespace switchblade

priv fn ref_rows(query: str) -> Option<Vec<DisplayRow>> {{
{nl.join(rows)}
    .None
}}

priv fn ref_footer(query: str) -> Option<Vec<FooterHint>> {{
{nl.join(footers)}
    .None
}}

pub fn ClipboardHistory.demo(now_s: i64) -> ClipboardHistory {{
    let h = ClipboardHistory.new()
{nl.join(clips)}
    h
}}
"""


def swap(src, path, old, new):
    file = src / path
    text = file.read_text()
    if text.count(old) != 1:
        sys.exit(f"reference.py: {path} has {text.count(old)} of {old!r}, expected one. Is Switchblade at the pinned commit?")
    file.write_text(text.replace(old, new))


def main(dumps, checkout):
    screens = {p.stem: json.loads(p.read_text()) for p in sorted(pathlib.Path(dumps).glob("*.json"))}
    src = pathlib.Path(checkout) / "src"
    (src / "zz_ui_compare.blood").write_text(module(screens))

    anchor = "    if st.query.len() > 0 || !(st.mode is ViewMode.Root) || !(st.scope is SearchScope.Root) || (st.input.active_arg is .Some) {"
    swap(src, "app/app_actions.blood", anchor,
         f"    if st.query == {quoted(screens['files']['query'])} {{ st.scope = SearchScope.Files }}\n"
         "    if st.mode is ViewMode.Root && ref_rows(st.query) is .Some(rows) { st.rows = move rows }\n" + anchor.replace("st.query.len() > 0", "ref_rows(st.query).is_some() || st.query.len() > 0"))
    swap(src, "views/view.blood",
         '    let hints_l = view_emit_footer_hints(mut vs, hints, full_clip)\n\n    let label = if opts.knobs_open { "" } else { root_footer_label(query, opts, rows.len()) }',
         '    let hints_l = view_emit_footer_hints(mut vs, ref_footer(query) ?? move hints, full_clip)\n\n    let label = if ref_footer(query).is_some() { "" } else { root_footer_label(query, opts, rows.len()) }')
    swap(src, "views/view.blood", 'ROOT_SEARCH_PLACEHOLDER: str = "Search apps, files, and commands…"',
         f"ROOT_SEARCH_PLACEHOLDER: str = {quoted(screens['first']['hint'])}")
    swap(src, "clipboard/view_clipboard.blood", 'CLIP_SEARCH_PLACEHOLDER: str = "Search clipboard…"',
         f"CLIP_SEARCH_PLACEHOLDER: str = {quoted(screens['clipboard']['hint'])}")
    swap(src, "clipboard/clipboard.blood", "pub fn ClipboardHistory.demo(now_s: i64)", "priv fn ClipboardHistory.demo_theirs(now_s: i64)")
    # Only a picture without a window gets the opaque ground, so without this the two sheets could not be compared.
    swap(src, "views/view.blood", "let backed = options.headless || (", "let backed = (")
    toast = "    if missed_toast.len() > 0 { app_set_toast(mut st, missed_toast, std.sys.Clock.now()) }\n"
    swap(src, "boot.blood", toast, toast +
         '    let ref_toast = std.os.env("UI_COMPARE_TOAST") ?? ""\n'
         "    if ref_toast.len() > 0 { app_set_toast(mut st, ref_toast, std.sys.Clock.now()) }\n")
    swap(src, "boot.blood",
         '"https://www.amazon.com/gp/css/order-history?ref_=nav_orders_first", "Your Orders - Brave", "Brave Browser"',
         '"", "", ""')


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
