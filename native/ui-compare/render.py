#!/usr/bin/env python3
"""Draws Switchblade's side of each pair, offscreen: no window opens."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

# Switchblade has no help screen.
SCREENS = {
    "first": ("root", None), "first-next": ("root", None),
    "selected-top": ("root", None), "selected-top-next": ("root", None), "selected-middle": ("root", None), "selected-bottom": ("root", None),
    "sum": ("root", None), "empty": ("root", None), "error": ("root", None),
    "preferences": ("settings", None), "snippet-form": ("snippets", "create-snippet"), "quicklink-form": ("quicklinks", "new-quicklink"),
    "clipboard": ("clipboard", None), "clipboard-next": ("clipboard", None),
    "files": ("root", None), "files-next": ("root", None),
}


def draw(binary, home, look, dumps, out, name):
    mode, card = SCREENS[name]
    dump = json.loads((dumps / f"{name}.json").read_text())
    words = [binary, "--demo", f"--{look}", "--headless-mode", mode]
    if card:
        words += ["--headless-card", card]
    if mode == "root" and dump["query"]:
        words += ["--headless-query", dump["query"]]
    if dump["downs"]:
        words += ["--headless-downs", str(dump["downs"])]
    picture = out / f"{name}.png"
    env = {"HOME": home, "PATH": "/usr/bin:/bin"}
    if name == "error":
        env["UI_COMPARE_TOAST"] = dump["error"]
    said = subprocess.run(words + ["--headless-render", str(picture)], env=env, capture_output=True, text=True, timeout=60)
    if said.returncode or not picture.exists():
        return f"{look} {name}: exit {said.returncode}\n{said.stderr[-2000:]}"


def main(binary, dumps, out, looks):
    failed = []
    for look in looks:
        folder = pathlib.Path(out) / look
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as home, ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
            jobs = [pool.submit(draw, binary, home, look, pathlib.Path(dumps) / look, folder, name) for name in SCREENS]
            failed += [job.result() for job in jobs if job.result()]
    if failed:
        sys.exit("\n".join(failed))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:] or ["dark", "light"])
