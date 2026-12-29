#!/bin/sh
set -eu
cd "$(dirname "$0")"
../../../old-app.sh
: "${BLOOD:=blood}"
mkdir -p .build
npm ci --silent
(cd .. && "$BLOOD" build preferences.parity.main -o parity/.build/preferences)
node bundle.mjs
exec node --no-warnings compare.mjs .build/preferences "$@"
