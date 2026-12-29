#!/bin/sh
set -eu
cd "$(dirname "$0")"
../../../old-app.sh
: "${BLOOD:=blood}"
mkdir -p .build
npm ci --silent
node_modules/.bin/esbuild ../../../../desktop/src/components/ItemForm.tsx --bundle --platform=node --format=esm --jsx=automatic \
  --external:react --external:react/jsx-runtime --external:@tauri-apps/* --log-level=warning --outfile=.build/ItemForm.mjs
(cd .. && "$BLOOD" build forms.parity.main -o parity/.build/forms)
exec node compare.mjs "$@"
