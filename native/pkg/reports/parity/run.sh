#!/bin/sh
set -eu
cd "$(dirname "$0")"
../../../old-app.sh
: "${BLOOD:=blood}"
export LC_ALL=en_US.UTF-8 NODE_PATH="$PWD/node_modules"
mkdir -p .build
npm ci --silent
(cd .. && "$BLOOD" build --release reports.parity.main -o parity/.build/reports)
node_modules/.bin/esbuild original.jsx --bundle --format=esm --platform=node --jsx=automatic \
  --external:react --external:react-dom --log-level=error --outfile=.build/original.mjs
running=
for zone in UTC America/Los_Angeles Asia/Kolkata Australia/Lord_Howe America/Argentina/Buenos_Aires special; do
  node compare.mjs "$zone" "${1:-600}" &
  running="$running $!"
done
failed=0
for one in $running; do wait "$one" || failed=1; done
[ "$failed" = 0 ] && echo "PASS" || { echo "FAIL"; exit 1; }
