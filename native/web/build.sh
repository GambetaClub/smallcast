#!/bin/sh
# Builds the live panel of the website into site/demo/. The result is committed, as the site is plain files.
# Needs node, cwebp and `brew install llvm@21 lld@21`: Apple's clang does not know WebAssembly. Then run stills.mjs.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$here/../..
site=$root/site/demo
: "${BLOOD:=blood}"
export BLOOD_CC="${BLOOD_CC:-/opt/homebrew/opt/llvm@21/bin/clang}" BLOOD_WASM_LD="${BLOOD_WASM_LD:-/opt/homebrew/opt/lld@21/bin/wasm-ld}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

mkdir -p "$site"
(cd "$here/.." && "$BLOOD" pkg fetch && "$BLOOD" build smallcast.web --cdylib --target wasm32-unknown-unknown --opt z -o "$work/smallcast.wasm")
# Packed here, as not every host packs WebAssembly on its way. Without -n the file would change with the clock.
gzip -9 -n -c "$work/smallcast.wasm" > "$site/smallcast.wasm.gz"
[ "${1:-}" != --code ] || exit 0

sh "$here/home.sh" "$work"
node "$here/world.mjs" "$work" "$site/world.json"
cp "$root"/docs/readme/pictures/*.svg "$site/"
cat "$root/THIRD_PARTY_NOTICES" "$here/notices.txt" > "$site/THIRD_PARTY_NOTICES"
swift "$here/icons.swift" "$work" "$work/home/Documents/call-notes.rtf" "$work/home/Documents/Trips/ferry-notes.pdf" "$work/home/Documents/Trips/trip-plan.ics"
for name in Notes rtf pdf ics; do cwebp -quiet -q 90 -alpha_q 100 "$work/$name.png" -o "$site/$name.webp"; done
ls -l "$site"
