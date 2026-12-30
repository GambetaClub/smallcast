#!/bin/sh
# BLOOD is Blood 0.0.19. native/parity/reference.py takes BLOOD28, SWITCHBLADE and PYTHON. EMOJI_TEST is Unicode's emoji-test.txt, if at hand; BENCH=1 also times both.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
: "${BLOOD:=blood}"
: "${PYTHON:=python3}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
reference=$here/../../../parity/reference.py
"$PYTHON" -I "$reference" clone "$work/switchblade"
BLOOD28=$("$PYTHON" -I "$reference" blood28)
(cd "$here/../../.." && BLOOD_TOOLCHAIN=local "$BLOOD" build emoji.parity.main -o "$work/ours")
export BLOOD BLOOD_TOOLCHAIN=local
"$PYTHON" "$here/compare.py" "$work/switchblade" "$BLOOD28" "$work/ours" "$work/cmp" "$@"
if [ -n "${BENCH:-}" ]; then
    (cd "$here/../../.." && "$BLOOD" build --release emoji.parity.main -o "$work/ours.release")
    (cd "$work/cmp/theirs" && HOME="$work/cmp/theirs-home" "$BLOOD28" build --release switchblade.main -o release)
    "$PYTHON" "$here/bench.py" "$work/ours.release" "$work/cmp/theirs/release" "$work/cmp/fixes.txt" "$work/cmp"
fi
