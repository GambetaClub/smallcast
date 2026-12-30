import os
import pathlib
import re
import subprocess
import sys

WHOLE = ["emoji/emoji", "emoji/emoji_data", "emoji/emoji_catalog_extra", "emoji/emoji_vibes",
         "emoji/emoji_combos", "emoji/emoji_draft", "emoji/emoji_skin_tone"]
PARTS = {
    "emoji/emoji_favorites": [
        "EMOJI_FAVORITES_TSV_HEADER", "EMOJI_FAVORITES_FILE", "EMOJI_FAV_EMPTY_BASE", "EmojiFavoriteStore",
        "emoji_favorite_glyph_valid", "emoji_favorite_base", "find", "add", "remove", "encode_tsv", "decode_tsv",
        "emoji_catalog_find_exact", "emoji_catalog_find_favorite", "emoji_is_favorite_entry",
        "emoji_toggle_favorite_entry", "emoji_apply_favorites", "emoji_fav_rows", "emoji_grid_row_count",
        "emoji_tile_row_col", "emoji_row_bounds", "emoji_grid_move_sectioned"],
    "views/view_modes": ["EMOJI_COLS"],
    "search/usage": None,
    "search/search": ["find_sub_from"],
    "search/index": ["SLASH_MASK_BIT", "ascii_byte_bit", "ascii_char_mask"],
    "search/matcher": ["m_eq_from", "osa_dist_le1_slice"],
    "input/text": ["bytes_into_str", "tsv_push_escaped", "tsv_unescape", "strip_cr", "utf8_floor", "draft_append_capped"],
}
SKIP = {"search/usage": ["encode_tsv", "decode_tsv", "usage_parse_u64", "usage_parse_i64", "usage_insert_top", "usage_push_stat_tsv", "usage_push_aff_tsv", "usage_upsert_stat", "usage_upsert_aff", "usage_decode_line"]}
HEAD = re.compile(r"^(?:pub |priv )?(?:fn|const|struct|enum|type) (?:\w+\.)?(\w+)")


def items(text):
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        start = i
        while i < len(lines) and lines[i].startswith(("///", "@", "//")):
            i += 1
        if i >= len(lines):
            return
        head = HEAD.match(lines[i])
        if not head:
            i = max(i, start) + 1
            continue
        depth = 0
        opened = False
        while i < len(lines):
            code = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', lines[i])
            code = code.split("//")[0]
            for c in code:
                if c in "{[(":
                    depth += 1
                    opened = True
                elif c in "}])":
                    depth -= 1
            i += 1
            if depth == 0 and (code.rstrip().endswith(("}", "]")) or " const " in " " + lines[start:i][-1] or (not opened and "{" not in code)):
                if not code.rstrip().endswith(("->", "=", ",")):
                    break
        yield head.group(1), "\n".join(lines[start:i])


def assemble(repo, out):
    repo, out = pathlib.Path(repo), pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name in WHOLE:
        (out / (pathlib.Path(name).name + ".blood")).write_text((repo / "src" / (name + ".blood")).read_text())
    for name, wanted in PARTS.items():
        found = dict()
        picked = []
        for item, body in items((repo / "src" / (name + ".blood")).read_text()):
            if (wanted is None and item not in SKIP.get(name, [])) or (wanted and item in wanted):
                picked.append(body)
                found[item] = True
        missing = set(wanted or []) - set(found)
        if missing:
            sys.exit(f"reference: {name} no longer has {sorted(missing)}")
        (out / ("part_" + pathlib.Path(name).name + ".blood")).write_text(
            "namespace switchblade\n\n" + "\n\n".join(picked) + "\n")


DUMP = """namespace switchblade

fn main() {
    let cat = builtin_emojis()
    provide { std.sys.Host } {
        for e in cat {
            let c = emoji_category_name(e.category)
            let k = if e.curated { "1" } else { "0" }
            std.sys.Stdio.write_out(std.bytes.of_str("$c\\t$k\\t${e.glyph}\\t${e.name}\\t${e.name_lower}\\t${e.name_compact}\\t${e.keywords}\\t${e.vibes}\\n")) catch { _ => {} }
        }
    }
}
"""


def build(repo, blood28, work, main, binary):
    work = pathlib.Path(work)
    source = work / "src"
    assemble(repo, source)
    (work / "workspace.blood").write_text('Workspace {\n    toolchain: "0.0.28"\n    members: ["src"]\n}\n')
    (source / "package.blood").write_text('Package {\n    name: "switchblade"\n    entry: "switchblade.main"\n}\n')
    (source / "main.blood").write_text(main)
    home = work.parent / (work.name + "-home")
    home.mkdir(exist_ok=True)
    run = subprocess.run([str(pathlib.Path(blood28).resolve()), "build", "switchblade.main", "-o", binary],
                         cwd=work, env=dict(os.environ, HOME=str(home)), capture_output=True, text=True)
    if run.returncode:
        sys.exit("reference: build failed\n" + run.stdout + run.stderr)
    return work / binary


def dump_theirs(repo, blood28, work):
    out = subprocess.run([str(build(repo, blood28, work, DUMP, "dump").resolve())], capture_output=True, check=True)
    return [line.split("\t") for line in out.stdout.decode().split("\n") if line]
