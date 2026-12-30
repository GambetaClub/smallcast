#!/usr/bin/env python3
"""Makes one small change to a copy of Switchblade. The comparison has to report each of them."""
import pathlib
import re
import sys


def one(src, path, old, new):
    file = src / path
    text = file.read_text()
    if text.count(old) != 1:
        sys.exit(f"mutate.py: {path} has {text.count(old)} of {old!r}, expected one")
    file.write_text(text.replace(old, new))


def lighter(value):
    """A linear channel, two steps of 255 away in its sRGB encoding."""
    coded = 12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055
    coded += 2 / 255 if coded < 0.5 else -2 / 255
    return coded / 12.92 if coded <= 0.04045 else ((coded + 0.055) / 1.055) ** 2.4


def shifted(row):
    for name in ("p3_r", "p3_g", "p3_b"):
        row = re.sub(rf"{name}: ([0-9.]+)", lambda m: f"{name}: {lighter(float(m.group(1))):.6f}", row)

    def packed(match):
        rgb = int(match.group(1), 16)
        parts = [(rgb >> at) & 255 for at in (16, 8, 0)]
        parts = [p + 2 if p < 128 else p - 2 for p in parts]
        return "srgb: 0x%02x%02x%02xu32" % tuple(parts)

    return re.sub(r"srgb: 0x([0-9a-f]{6})u32", packed, row)


def colour(src):
    """The resting text colour, the seventh row of each ink table."""
    file = src / "ui/theme.blood"
    lines = file.read_text().split("\n")
    for table in ("DARK_INK_TABLE", "LIGHT_INK_TABLE"):
        start = next((i for i, line in enumerate(lines) if f"const {table}:" in line), None)
        if start is None:
            sys.exit(f"mutate.py: no {table}")
        rows = [i for i in range(start + 1, start + 70) if "ColorRow {" in lines[i]]
        lines[rows[6]] = shifted(lines[rows[6]])
    file.write_text("\n".join(lines))


def row(src):
    one(src, "views/view.blood", "lv.row_y(scroll_y, row_idx), lv.row_height(row_idx), is_sel,",
        "lv.row_y(scroll_y, row_idx) + if row_idx == 1 { 0.5 } else { 0.0 }, lv.row_height(row_idx), is_sel,")


def type_size(src):
    one(src, "ui/design.blood", "priv const TYPE_ROW: f32 = 14.0", "priv const TYPE_ROW: f32 = 14.5")


if __name__ == "__main__":
    {"row": row, "colour": colour, "type": type_size}[sys.argv[1]](pathlib.Path(sys.argv[2]) / "src")
