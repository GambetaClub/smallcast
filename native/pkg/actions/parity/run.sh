#!/usr/bin/env bash
# BLOOD is Blood 0.0.19. native/parity/reference.py takes BLOOD28, SWITCHBLADE and PYTHON.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
: "${PYTHON:=python3}"
reference=$here/../../../parity/reference.py
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
"$PYTHON" -I "$reference" tree "$work/theirs"
"$PYTHON" -I "$here/cases.py" "$work/cases.tsv"
"$PYTHON" -I "$here/patch_theirs.py" "$work/theirs"
sed "s#@CASES@#$work/cases.tsv#; s#@OUT@#$work/theirs.txt#" "$here/theirs.blood.in" > "$work/theirs/src/zz_parity_tests.blood"
"$PYTHON" -I "$reference" run "$work/theirs" test -k "parity dump"
(cd "$here/../../.." && "${BLOOD:-blood}" build --opt 2 actions.parity.main -o "$work/ours")
"$work/ours" editors | diff "$here/editors.txt" -
"$work/ours" "$work/cases.tsv" > "$work/ours.txt"
"$PYTHON" -I "$here/compare.py" "$work/cases.tsv" "$work/theirs.txt" "$work/ours.txt"
