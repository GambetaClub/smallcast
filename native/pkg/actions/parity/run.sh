#!/usr/bin/env bash
# SWITCHBLADE: a clone of anomalyco/switchblade at 63addd1 whose own tests run. BLOOD28: blood 0.0.28.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
: "${SWITCHBLADE:?}" "${BLOOD28:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp -R "$SWITCHBLADE" "$work/theirs"
python3 -I "$here/cases.py" "$work/cases.tsv"
python3 -I "$here/patch_theirs.py" "$work/theirs"
sed "s#@CASES@#$work/cases.tsv#; s#@OUT@#$work/theirs.txt#" "$here/theirs.blood.in" > "$work/theirs/src/zz_parity_tests.blood"
(cd "$work/theirs" && HOME="${HOME28:-$HOME}" "$BLOOD28" test -k "parity dump")
(cd "$here/../../.." && "${BLOOD:-blood}" build --opt 2 actions.parity.main -o "$work/ours")
"$work/ours" editors | diff "$here/editors.txt" -
"$work/ours" "$work/cases.tsv" > "$work/ours.txt"
python3 -I "$here/compare.py" "$work/cases.tsv" "$work/theirs.txt" "$work/ours.txt"
