#!/usr/bin/env bash
# BLOOD is Blood 0.0.19; native/parity/reference.py takes BLOOD28, SWITCHBLADE and PYTHON.
set -euo pipefail
cd "$(dirname "$0")"
: "${BLOOD:=blood}"
: "${PYTHON:=python3}"
reference=../../../parity/reference.py
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
driver=theirs.blood.in
entry=switchblade.parity.main
[[ ${BENCH:-} ]] && driver=bench_theirs.blood.in entry=switchblade.bench.main
"$PYTHON" -I "$reference" tree "$work/ref" "$driver=zz_parity.blood"
"$PYTHON" -I "$reference" run "$work/ref" build "$entry" -o "$work/theirs"

if [[ ${BENCH:-} ]]; then
  (cd ../.. && "$BLOOD" build texttools.bench.main -o "$work/ours")
  "$PYTHON" -I bench.py "$work/ours" "$work/theirs" "$work"
else
  (cd ../.. && "$BLOOD" build texttools.parity.main -o "$work/ours")
  "$PYTHON" -I compare.py "$work/ours" "$work/theirs" "$work"
fi
