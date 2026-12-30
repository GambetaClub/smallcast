#!/usr/bin/env bash
# BLOOD is Blood 0.0.19; native/parity/reference.py takes BLOOD28, SWITCHBLADE and PYTHON.
# Nothing is asked over the network: every answer is made up here.
set -euo pipefail
cd "$(dirname "$0")"
: "${BLOOD:=blood}"
: "${PYTHON:=python3}"
reference=../../../parity/reference.py
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
"$PYTHON" -I "$reference" tree "$work/ref" theirs.blood.in=zz_parity.blood
"$PYTHON" -I "$reference" run "$work/ref" build switchblade.parity.main -o "$work/theirs"
(cd ../.. && "$BLOOD" build online.parity.main -o "$work/ours")
if [[ ${BENCH:-} ]]; then
  "$PYTHON" -I bench.py "$work/ours" "$work/theirs" "$work"
else
  "$PYTHON" -I compare.py "$work/ours" "$work/theirs" "$work" "$work/ref"
fi
