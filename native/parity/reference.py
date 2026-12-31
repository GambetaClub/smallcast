import hashlib
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import tempfile

SWITCHBLADE = "https://github.com/anomalyco/switchblade"
COMMIT = "63addd12b6861b5e75c6711b297fe5cae9e29952"
RELEASE = "https://github.com/anomalyco/blood/releases/download/v0.0.28/"
ARCHIVES = {
    ("Darwin", "arm64"): ("macos-arm64", "67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1"),
    ("Linux", "x86_64"): ("linux-x86_64", "6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b"),
    ("Linux", "aarch64"): ("linux-arm64", "657610f36a2c0b04148a651f2f1308f58ef304e11f2991a4b7e0ad2207db1bce"),
}
LINUX_LIBS = "gui2linux wgpu_native cairo png16 harfbuzz fontconfig freetype wayland-client xkbcommon xcb".split()
USAGE = """reference.py blood28 [FOLDER]              print blood 0.0.28: BLOOD28, or a pinned download into FOLDER
reference.py clone DEST                    Switchblade at the pinned commit, from SWITCHBLADE
reference.py tree DEST [DRIVER=NAME ...]   the same, ready to build, with each DRIVER as src/NAME
reference.py run TREE ARGS...              blood 0.0.28 ARGS in TREE, with a HOME of its own beside it"""


def blood28(folder=None):
    if os.environ.get("BLOOD28"):
        return pathlib.Path(os.environ["BLOOD28"]).resolve()
    folder = pathlib.Path(folder or pathlib.Path(tempfile.gettempdir()) / "smallcast-blood28").resolve()
    found = folder / "toolchain"
    if not (found / "blood").exists():
        host = (platform.system(), platform.machine())
        if host not in ARCHIVES:
            sys.exit(f"reference: no Blood 0.0.28 for {' '.join(host)}; set BLOOD28")
        name, wanted = ARCHIVES[host]
        name = f"blood-0.0.28-{name}.tar.gz"
        folder.mkdir(parents=True, exist_ok=True)
        part = pathlib.Path(tempfile.mkdtemp(dir=folder))
        try:
            subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", str(part / name), RELEASE + name], check=True)
            if hashlib.sha256((part / name).read_bytes()).hexdigest() != wanted:
                sys.exit("reference: the Blood 0.0.28 download does not match its pinned SHA-256")
            (part / "toolchain").mkdir()
            subprocess.run(["tar", "-xzf", str(part / name), "-C", str(part / "toolchain")], check=True)
            try:
                os.rename(part / "toolchain", found)
            except OSError:
                if not (found / "blood").exists():
                    raise
        finally:
            shutil.rmtree(part, ignore_errors=True)
    return found / "blood"


def environment(tree):
    home = pathlib.Path(tree).resolve().parent / "home28"
    home.mkdir(exist_ok=True)
    env = {**os.environ, "HOME": str(home), "BLOOD_TOOLCHAIN": "local", "BLOOD_TOOLCHAIN_AUTO": "0"}
    if platform.system() == "Darwin":
        env.setdefault("MACOSX_DEPLOYMENT_TARGET", "15.0")
    return env


def clone(dest):
    dest = pathlib.Path(dest).resolve()
    if not (dest / ".git").exists():
        subprocess.run(["git", "clone", "--quiet", os.environ.get("SWITCHBLADE") or SWITCHBLADE, str(dest)], check=True)
    subprocess.run(["git", "-C", str(dest), "checkout", "--quiet", "--force", COMMIT], check=True)
    head = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"], check=True, capture_output=True, text=True)
    if head.stdout.strip() != COMMIT:
        sys.exit("reference: Switchblade is not at the pinned commit")
    return dest


def stand_ins(tree):
    # A Linux test machine lacks Switchblade's window and GPU libraries, and no compared call reaches them.
    libs = tree / "libs/ui/.build/linux"
    libs.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        stub, built = pathlib.Path(work) / "stub.c", pathlib.Path(work) / "stub.o"
        stub.write_text("".join(f"void {n}(void){{__builtin_trap();}}\n" for n in ["blood_ui_font_metrics", "blood_ui_measure_text"]))
        subprocess.run(["clang", "-c", str(stub), "-o", str(built)], check=True)
        for name in LINUX_LIBS:
            archive = libs / f"lib{name}.a"
            if archive.exists():
                archive.unlink()
            subprocess.run(["ar", "rcs", str(archive)] + ([str(built)] if name == "gui2linux" else []), check=True)


def tree(dest, drivers=()):
    dest = clone(dest)
    if platform.system() == "Linux":
        stand_ins(dest)
    for source, name in drivers:
        shutil.copyfile(source, dest / "src" / name)
    return dest


def main(command, *args):
    if command == "blood28":
        print(blood28(*args))
    elif command == "clone":
        clone(*args)
    elif command == "tree":
        tree(args[0], [pair.rsplit("=", 1) for pair in args[1:]])
    elif command == "run":
        sys.exit(subprocess.run([str(blood28()), *args[1:]], cwd=args[0], env=environment(args[0])).returncode)
    else:
        sys.exit(USAGE)


if __name__ == "__main__":
    main(*sys.argv[1:] or ["help"])
