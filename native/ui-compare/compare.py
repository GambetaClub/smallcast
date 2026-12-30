#!/usr/bin/env python3
"""Compares pictures pixel by pixel and measures their main edges. Sizes are printed in points, two pixels each."""
import argparse
import collections
import json
import multiprocessing
import pathlib
import struct
import sys
import zlib

SCALE = 2
SCREENS = [("first", "first screen"), ("selected-top", "search results, selection at the top"),
           ("selected-middle", "selection in the middle"), ("selected-bottom", "selection at the bottom"),
           ("clipboard", "clipboard list"), ("files", "file list"), ("sum", "a sum"), ("empty", "empty result"),
           ("error", "error state"), ("preferences", "preferences"), ("snippet-form", "snippet form"),
           ("quicklink-form", "quicklink form"), ("help", "help")]
EDGES = ["field rule", "field bottom", "first row top", "row height", "row pitch", "icon left", "title left", "footer top", "footer rule"]


class Picture:
    def __init__(self, width, height, rows):
        self.width, self.height, self.rows = width, height, rows

    def at(self, x, y):
        return self.rows[y][4 * x:4 * x + 4]


def read_png(path):
    data = pathlib.Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        sys.exit(f"compare.py: {path} is no PNG")
    at, packed = 8, []
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + length]
        at += 12 + length
        if kind == b"IHDR":
            width, height, depth, colour, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or colour not in (2, 6) or interlace:
                sys.exit(f"compare.py: {path} is not a plain 8-bit RGB or RGBA picture")
        elif kind == b"IDAT":
            packed.append(body)
    step = 4 if colour == 6 else 3
    raw = zlib.decompress(b"".join(packed))
    stride = width * step
    before, rows = bytearray(stride), []
    for y in range(height):
        start = y * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        if kind == 1:
            for i in range(step, stride):
                line[i] = (line[i] + line[i - step]) & 255
        elif kind == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, before))
        elif kind == 3:
            for i in range(stride):
                line[i] = (line[i] + (((line[i - step] if i >= step else 0) + before[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(stride):
                a = line[i - step] if i >= step else 0
                c = before[i - step] if i >= step else 0
                b = before[i]
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        before = line
        if step == 3:
            full = bytearray(b"\xff" * (width * 4))
            for channel in range(3):
                full[channel::4] = line[channel::3]
            rows.append(bytes(full))
        else:
            rows.append(bytes(line))
    return Picture(width, height, rows)


def write_png(path, picture):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    raw = b"".join(b"\0" + row for row in picture.rows)
    head = struct.pack(">IIBBBBB", picture.width, picture.height, 8, 6, 0, 0, 0)
    pathlib.Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def compare(one, other, rects):
    """The share of unmasked pixels that differ, the largest difference of a channel, and a picture of where."""
    width, height = max(one.width, other.width), max(one.height, other.height)
    differ, masked, largest, out = 0, 0, 0, []
    for y in range(height):
        hidden = bytearray(width)
        for x0, y0, w, h in rects:
            if y0 * SCALE <= y < (y0 + h) * SCALE:
                for x in range(x0 * SCALE, min(width, (x0 + w) * SCALE)):
                    hidden[x] = 1
        masked += sum(hidden)
        a = one.rows[y] if y < one.height else b""
        b = other.rows[y] if y < other.height else b""
        line = bytearray(4 * width)
        for x in range(width):
            p, q = a[4 * x:4 * x + 4] if x < one.width else b"", b[4 * x:4 * x + 4] if x < other.width else b""
            grey = (sum(q[:3]) // 12 + 24) if q else 0
            if hidden[x]:
                line[4 * x:4 * x + 4] = (40, 90, 200, 255)
                continue
            if p != q:
                differ += 1
                far = max(abs(i - j) for i, j in zip(p, q)) if p and q else 255
                largest = max(largest, far)
                line[4 * x:4 * x + 4] = (255, 40, 40, 255)
            else:
                line[4 * x:4 * x + 4] = (grey, grey, grey, 255)
        out.append(bytes(line))
    area = width * height - masked
    return {"share": differ / area, "pixels": differ, "largest": largest, "masked": masked / (width * height)}, Picture(width, height, out)


def apart(p, q, by):
    return any(abs(i - j) > by for i, j in zip(p, q))


def bands(picture):
    """Runs of pixel rows that hold anything other than the background at their left edge."""
    margin, edge, found, start, last = 32, 12, [], None, None
    for y in range(edge, picture.height - edge):
        back = picture.at(margin, y)
        line = picture.rows[y]
        ink = line[4 * margin:4 * (picture.width - margin)] != back * (picture.width - 2 * margin) and any(
            apart(line[4 * x:4 * x + 4], back, 6) for x in range(margin, picture.width - margin))
        if ink:
            if start is None:
                start = y
            elif y - last > 3:
                found.append((start, last + 1))
                start = y
            last = y
    if start is not None:
        found.append((start, last + 1))
    return found


def rules(picture):
    """Lines of at most three pixels across at least 80 of 100 of the width, with the same on both sides."""
    def changed(one, other):
        return sum(1 for x in range(0, picture.width, 4) if apart(one[4 * x:4 * x + 4], other[4 * x:4 * x + 4], 3))

    found, y, wide = [], 4, 0.8 * picture.width / 4
    while y < picture.height - 8:
        above, here = picture.rows[y - 1], picture.rows[y]
        if here != above and changed(above, here) >= wide:
            end = y + 1
            while end < y + 4 and picture.rows[end] == here:
                end += 1
            if end - y <= 3 and changed(picture.rows[end], here) >= wide and changed(picture.rows[end], above) < wide / 4:
                found.append(y)
                y = end + 1
                continue
        y += 1
    return found


def highlight(picture, moved):
    """Where the selected row lies in `picture`, given the same screen with the selection one row further down.
    The list is on the left, so only the left two fifths say which colour a selected row has."""
    plain = collections.Counter(picture.at(x, y) for y in range(0, picture.height, 4) for x in range(0, picture.width, 4)).most_common(1)[0][0]
    changed = collections.Counter()
    for y in range(picture.height):
        if picture.rows[y] != moved.rows[y]:
            for x in range(0, picture.width * 2 // 5, 4):
                if picture.at(x, y) != moved.at(x, y) and picture.at(x, y) != plain:
                    changed[picture.at(x, y)] += 1
    if not changed:
        return None
    colour = changed.most_common(1)[0][0]
    hit = []
    for y in range(picture.height):
        xs = [x for x in range(picture.width) if picture.at(x, y) == colour and moved.at(x, y) != colour] if picture.rows[y] != moved.rows[y] else []
        if len(xs) > picture.width // 4:
            hit.append((y, xs[0], xs[-1] + 1))
    if not hit:
        return None
    run = [hit[0]]
    for entry in hit[1:]:
        if entry[0] - run[-1][0] > 3:
            break
        run.append(entry)
    top, bottom, left, right = run[0][0], run[-1][0] + 1, min(e[1] for e in run), max(e[2] for e in run)

    def rim(y):
        """A row at an edge of the highlight that is at least half way to its colour."""
        half = max(abs(i - j) for i, j in zip(colour, plain)) // 2
        held = sum(1 for x in range(left, right, 4) if apart(picture.at(x, y), plain, half) and picture.at(x, y) != moved.at(x, y))
        return held > (right - left) // 8

    while top > 0 and rim(top - 1):
        top -= 1
    while bottom < picture.height and rim(bottom):
        bottom += 1
    return {"top": top, "bottom": bottom, "left": left, "right": right, "colour": colour}


def columns(picture, row):
    """Runs of pixel columns that are drawn on inside the selected row: the icon first, then the title."""
    found, start, last = [], None, None
    for x in range(row["left"] + 8, row["right"] - 8):
        if any(apart(picture.at(x, y), row["colour"], 10) for y in range(row["top"] + 8, row["bottom"] - 8)):
            if start is None:
                start = x
            elif x - last > 9:
                found.append(start)
                start = x
            last = x
    if start is not None:
        found.append(start)
    return found


def measure(picture, following):
    height = picture.height
    lines, inked = rules(picture), bands(picture)
    top = [y for y in lines if y < 0.3 * height]
    bottom = [y for y in lines if y > 0.75 * height]
    out = {"field rule": top[0] if top else None, "footer rule": bottom[-1] if bottom else None,
           "field bottom": inked[0][1] if inked else None, "footer top": inked[-1][0] if inked else None,
           "first row top": None, "row height": None, "row pitch": None, "icon left": None, "title left": None}
    row_colour = None
    if following is not None and (following.width, following.height) == (picture.width, height):
        first, second = highlight(picture, following), highlight(following, picture)
        if first:
            row_colour = first["colour"]
            out["first row top"], out["row height"] = first["top"], first["bottom"] - first["top"]
            found = columns(picture, first)
            out["icon left"] = found[0] if found else None
            out["title left"] = found[1] if len(found) > 1 else None
            if second:
                out["row pitch"] = second["top"] - first["top"]
    sizes = {name: None if value is None else value / SCALE for name, value in out.items()}
    plain = collections.Counter(picture.at(x, y) for y in range(0, height, 4) for x in range(0, picture.width, 4)).most_common(1)[0][0]
    return sizes | {"background": plain.hex(), "selection": row_colour and row_colour.hex()}


def shown(value):
    return "–" if value is None else f"{value:g}"


def one_screen(job):
    look, name, ours, theirs, out, rects = job
    a, b = read_png(ours / f"{name}.png"), read_png(theirs / f"{name}.png")
    result, picture = compare(a, b, rects)
    following = [d / f"{name}-next.png" for d in (ours, theirs)]
    result["edges"] = {"smallcast": measure(a, read_png(following[0]) if following[0].exists() else None),
                       "Switchblade": measure(b, read_png(following[1]) if following[1].exists() else None)}
    result["sizes"] = [f"{a.width // SCALE}×{a.height // SCALE}", f"{b.width // SCALE}×{b.height // SCALE}"]
    write_png(out / f"{name}-diff.png", picture)
    (out / f"{name}-smallcast.png").write_bytes((ours / f"{name}.png").read_bytes())
    (out / f"{name}-switchblade.png").write_bytes((theirs / f"{name}.png").read_bytes())
    return look, name, result


def report(args):
    mask = json.loads(args.mask.read_text())
    jobs = []
    for look in args.looks:
        out = args.out / look
        out.mkdir(parents=True, exist_ok=True)
        for name, _ in SCREENS:
            ours, theirs = args.ours / look / f"{name}.png", args.theirs / look / f"{name}.png"
            if ours.exists() and theirs.exists():
                rects = [m["rect"] for m in mask if name in m["screens"]]
                jobs.append((look, name, args.ours / look, args.theirs / look, out, rects))
    with multiprocessing.Pool() as pool:
        results = {(look, name): result for look, name, result in pool.map(one_screen, jobs)}
    lines = ["# smallcast against Switchblade", "", "Sizes in points. A pixel differs if any of its four channels differs at all.", "",
             "| Screen | Look | Size smallcast / Switchblade | Pixels that differ | Largest difference | Masked |", "|---|---|---|---|---|---|"]
    missing = []
    for name, title in SCREENS:
        for look in args.looks:
            r = results.get((look, name))
            if r is None:
                have = [side for side, folder in (("smallcast", args.ours), ("Switchblade", args.theirs)) if (folder / look / f"{name}.png").exists()]
                missing.append(f"- {title}, {look}: only {', '.join(have) or 'neither'} has a picture")
                if have != ["smallcast"] or name != "help":
                    args.failed = True
                continue
            lines.append(f"| {title} | {look} | {r['sizes'][0]} / {r['sizes'][1]} | {100 * r['share']:.2f} % | {r['largest']} | {100 * r['masked']:.2f} % |")
    lines += ["", "## Edges, smallcast / Switchblade", "", "| Screen | Look | " + " | ".join(EDGES) + " |", "|---|---|" + "---|" * len(EDGES)]
    for name, title in SCREENS:
        for look in args.looks:
            r = results.get((look, name))
            if r:
                cells = [f"{shown(r['edges']['smallcast'][e])} / {shown(r['edges']['Switchblade'][e])}" for e in EDGES]
                lines.append(f"| {title} | {look} | " + " | ".join(cells) + " |")
    lines += ["", "## Colours, smallcast / Switchblade", "", "Red, green, blue and alpha. The background is the most common colour of the picture.", "",
              "| Screen | Look | background | selection |", "|---|---|---|---|"]
    for name, title in SCREENS:
        for look in args.looks:
            r = results.get((look, name))
            if r:
                cells = [f"{r['edges']['smallcast'][c] or '–'} / {r['edges']['Switchblade'][c] or '–'}" for c in ("background", "selection")]
                lines.append(f"| {title} | {look} | " + " | ".join(cells) + " |")
    lines += ["", "## Masked", ""] + [f"- {m['rect']} (x, y, width, height) on {', '.join(m['screens'])}: {m['reason']}" for m in mask]
    lines += ["", "## Without a pair", ""] + (missing or ["- none"])
    text = "\n".join(lines) + "\n"
    (args.out / "table.md").write_text(text)
    (args.out / "table.json").write_text(json.dumps({f"{look}/{name}": r for (look, name), r in results.items()}, indent=1))
    print(text)
    return 1 if args.failed or not results else 0


def differing(one, other):
    """The pictures of `one` that differ from those of the same name in `other`, with how much."""
    names = sorted(p.relative_to(one) for p in one.rglob("*.png"))
    if not names or names != sorted(p.relative_to(other) for p in other.rglob("*.png")):
        sys.exit(f"compare.py: {one} and {other} do not hold the same pictures")
    found = []
    for name in names:
        result, _ = compare(read_png(one / name), read_png(other / name), [])
        if result["pixels"]:
            found.append((str(name), result))
    return len(names), found


def proof(args):
    total, found = differing(args.ours, args.theirs)
    worst = max((r["largest"] for _, r in found), default=0)
    print(f"{args.what}: {len(found)} of {total} pictures differ, largest difference {worst}")
    for name, r in found:
        print(f"  {name}: {r['pixels']} pixels, largest {r['largest']}")
    if bool(found) != args.differs:
        print(f"FAIL  expected {'a difference' if args.differs else 'no difference'}")
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_subparsers(dest="mode", required=True)
    r = modes.add_parser("report")
    r.add_argument("ours", type=pathlib.Path)
    r.add_argument("theirs", type=pathlib.Path)
    r.add_argument("out", type=pathlib.Path)
    r.add_argument("--mask", type=pathlib.Path, default=pathlib.Path(__file__).with_name("mask.json"))
    r.add_argument("--looks", nargs="+", default=["dark", "light"])
    r.set_defaults(run=report, failed=False)
    p = modes.add_parser("proof")
    p.add_argument("what")
    p.add_argument("ours", type=pathlib.Path)
    p.add_argument("theirs", type=pathlib.Path)
    p.add_argument("--differs", action="store_true")
    p.set_defaults(run=proof)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
