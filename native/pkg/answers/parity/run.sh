#!/usr/bin/env bash
# run.sh [SEED] compares with Switchblade; run.sh bench times both.
set -euo pipefail
cd "$(dirname "$0")"
export BLOOD_TOOLCHAIN_AUTO=0 PYTHONDONTWRITEBYTECODE=1
: "${BLOOD:=blood}"
: "${PYTHON:=python3}"
reference=$PWD/../../../parity/reference.py
work=$PWD/.build
mkdir -p "$work"

if [[ ! -x $work/theirs ]]; then
  rm -rf "$work/switchblade" "$work/reference"
  "$PYTHON" -I "$reference" clone "$work/switchblade"

  from=$work/switchblade/src
  to=$work/reference/src
  mkdir -p "$to"
  for name in calc calc_math color color_format convert convert_decimal convert_expr convert_fx convert_units datetime datetime_calc datetime_zones; do
    cp "$from/calc/$name.blood" "$to/"
  done
  cp "$from/input/text.blood" "$to/"
  # The rest of these three files is the app: windows, settings and network.
  sed '363,369d' "$from/calc/locale.blood" > "$to/locale.blood"
  sed -n '1,474p' "$from/widgets/rates.blood" > "$to/rates.blood"
  { echo "namespace switchblade"; grep '^priv const DEFAULT_CURRENCY: ' "$from/settings/default_currency.blood"; } > "$to/default_currency.blood"
  cp reference.blood.in "$to/main.blood"
  echo 'Package { name: "switchblade", entry: "switchblade.main", caps: [.Fs, .Env, .Stdio, .Clock] }' > "$work/reference/package.blood"
  echo 'Workspace { members: ["."], toolchain: "0.0.28" }' > "$work/reference/workspace.blood"
  "$PYTHON" -I "$reference" run "$work/reference" build switchblade.main -o "$work/theirs"
fi

(cd ../tools && "$BLOOD" build answers.tools.main -o "$work/ours")
if [[ ${1:-} == bench ]]; then
  "$PYTHON" bench.py "$work/ours" "$work/theirs"
else
  "$PYTHON" parity.py "$work/ours" "$work/theirs" "$work/switchblade/src/calc" "${1:-1}"
fi
