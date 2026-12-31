#!/bin/sh
# Compares the committed site/demo/smallcast.wasm.gz with the launcher built for this Mac, on the same invented data.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
: "${BLOOD:=blood}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$here/.build"
(cd "$here/../.." && "$BLOOD" pkg fetch && "$BLOOD" build smallcast.web.parity.main -o "$here/.build/launcher")
sh "$here/../home.sh" "$work"
rm "$work/home/.local/bin/fsearch"
cp "$here/fsearch.mjs" "$work/home/.local/bin/fsearch"
node "$here/../world.mjs" "$work" "$work/world.json"
node "$here/compare.mjs" "$here/.build/launcher" "$work" "$work/world.json"
