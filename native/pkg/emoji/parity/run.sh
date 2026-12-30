#!/bin/sh
# BLOOD is Blood 0.0.19 and BLOOD28 is 0.0.28, which Switchblade needs; EMOJI_TEST is Unicode's emoji-test.txt, if at hand; BENCH=1 also times both.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
: "${BLOOD:=blood}"
: "${PYTHON:=python3}"
: "${BLOOD28:?set BLOOD28 to the full path of blood 0.0.28}"
: "${SWITCHBLADE_REPO:=https://github.com/anomalyco/switchblade}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git clone --quiet "$SWITCHBLADE_REPO" "$work/switchblade"
git -C "$work/switchblade" checkout --quiet 63addd1
(cd "$here/../../.." && BLOOD_TOOLCHAIN=local "$BLOOD" build emoji.parity.main -o "$work/ours")
export BLOOD BLOOD_TOOLCHAIN=local
"$PYTHON" "$here/compare.py" "$work/switchblade" "$BLOOD28" "$work/ours" "$work/cmp" "$@"
if [ -n "${BENCH:-}" ]; then
    (cd "$here/../../.." && "$BLOOD" build --release emoji.parity.main -o "$work/ours.release")
    (cd "$work/cmp/theirs" && HOME="$work/cmp/theirs-home" "$BLOOD28" build --release switchblade.main -o release)
    "$PYTHON" "$here/bench.py" "$work/ours.release" "$work/cmp/theirs/release" "$work/cmp/fixes.txt" "$work/cmp"
fi
