#!/bin/sh
# Linux only: the outside judges are GNU du and stat. Nothing outside a temporary folder is moved.
# With SWITCHBLADE (a clone at 63addd1) and BLOOD28 (Blood 0.0.28), their own functions are compared too.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
: "${BLOOD:=blood}" "${PYTHON:=python3}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
(cd "$here/../../.." && "$BLOOD" build --release storage.parity.main -o "$work/parity")
"$work/parity" cask > "$work/cask"
"$PYTHON" - "$work/cask" <<'P'
import sys
got = [x.split() for x in open(sys.argv[1])]
for row in got:
    want = "true" if row[0] in ("tap", "ref") or row[:4] == ["match", "sample-tool", "2", "Sample.app"] else "false"
    assert row[-1] == want, row
print(f"receipts, tokens, taps and names: {len(got)} of Switchblade's cases")
P
"$PYTHON" "$here/check.py" "$work/parity"
if [ -z "${SWITCHBLADE:-}" ] || [ -z "${BLOOD28:-}" ]; then
  echo "their functions: NOT RUN (set SWITCHBLADE and BLOOD28)"
  exit 0
fi
mkdir "$work/theirs" "$work/home"
"$PYTHON" -I "$here/extract.py" "$SWITCHBLADE" > "$work/theirs/lib.blood"
{ cat "$here/theirs.txt"; sed 1,2d "$here/gen.blood"; } > "$work/theirs/parity_tests.blood"
printf 'Package {\n    name: "switchblade"\n}\n' > "$work/theirs/package.blood"
(cd "$work/theirs" && HOME="$work/home" "$BLOOD28" test -k parity --show-output) > "$work/their.out" 2>&1
"$work/parity" pure 2> "$work/mine.out"
"$PYTHON" - "$work/mine.out" "$work/their.out" <<'P'
import sys
mine = open(sys.argv[1]).read().split("\n")[:-1]
theirs = open(sys.argv[2]).read().split("\n")
start = theirs.index(next(x for x in theirs if x.startswith("accept ")))
differ = [i for i, x in enumerate(mine) if theirs[start + i] != x]
for i in differ[:10]:
    print("mine  ", mine[i][:200], "\ntheirs", theirs[start + i][:200])
print(f"their functions: {len(mine)} lines, {len(differ)} differ")
sys.exit(1 if differ else 0)
P
