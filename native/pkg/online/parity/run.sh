#!/usr/bin/env bash
# Needs BLOOD (0.0.19, ours), BLOOD28 (0.0.28, the reference's), clang, git and python3.
# Nothing is asked over the network: every answer is made up here.
set -euo pipefail
cd "$(dirname "$0")"
: "${BLOOD:=blood}"
: "${BLOOD28:?set BLOOD28 to the blood 0.0.28 executable, which Switchblade needs}"
: "${SWITCHBLADE:=https://github.com/anomalyco/switchblade}"
commit=63addd1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/ref" "$work/home" "$work/stubs"

git clone --quiet "$SWITCHBLADE" "$work/ref"
git -C "$work/ref" checkout --quiet "$commit"
cp theirs.blood.in "$work/ref/src/zz_parity.blood"

printf 'void blood_ui_font_metrics(void){__builtin_trap();}\nvoid blood_ui_measure_text(void){__builtin_trap();}\n' > "$work/stubs/stubs.c"
clang -c "$work/stubs/stubs.c" -o "$work/stubs/stubs.o"
ar rcs "$work/stubs/libgui2linux.a" "$work/stubs/stubs.o"
for lib in wgpu_native harfbuzz wayland-client xkbcommon; do ar rcs "$work/stubs/lib$lib.a"; done

(cd "$work/ref" && HOME="$work/home" LIBRARY_PATH="$work/stubs" "$BLOOD28" build switchblade.parity.main -o "$work/theirs")
(cd ../.. && "$BLOOD" build online.parity.main -o "$work/ours")
if [[ ${BENCH:-} ]]; then
  python3 -I bench.py "$work/ours" "$work/theirs" "$work"
else
  python3 -I compare.py "$work/ours" "$work/theirs" "$work" "$work/ref"
fi
