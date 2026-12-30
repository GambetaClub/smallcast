"""Breaks a copy of the package on purpose and expects the comparison to notice each time."""
import pathlib
import shutil
import subprocess

PACKAGE = pathlib.Path(__file__).resolve().parent.parent

BREAKS = [
    ("the bonus of a curated emoji", "score.blood", "CURATED_BONUS: u64 = 350", "CURATED_BONUS: u64 = 349"),
    ("swapped letters as a typo", "score.blood", "i + 1 < la && a[i] == b[i + 1] &&", "i + 1 < la && false &&"),
    ("one couple left without a tone", "tone.blood", '"👩‍❤️‍👩" => .Some(', '"👩‍❤️‍👩x" => .Some('),
    ("how long an emoji counts as recent", "usage.blood", "RECENT: f64 = 0.05", "RECENT: f64 = 0.06"),
    ("moving down onto a shorter row", "moving.blood", "std.num.min(start + col, end - 1)", "std.num.min(start, end - 1)"),
]


def build(blood, work, name, file=None, old=None, new=None):
    root = work / name
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(PACKAGE, root / "pkg" / "emoji")
    (root / "workspace.blood").write_text('Workspace {\n    members: ["pkg/emoji"]\n    toolchain: "0.0.19"\n}\n')
    if file:
        path = root / "pkg" / "emoji" / file
        text = path.read_text(encoding="utf-8")
        assert text.count(old) == 1, f"{name}: {old!r} is not in {file} exactly once"
        path.write_text(text.replace(old, new), encoding="utf-8")
    subprocess.run([blood, "build", "emoji.parity.main", "-o", "ours"], cwd=root, check=True, capture_output=True)
    return str(root / "ours")
