#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
../../../old-app.sh

jsc=/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc
if [[ ! -x $jsc ]]; then
  echo "parity/run.sh needs macOS: the app's JavaScript runs in the system JavaScriptCore, and $jsc is missing" >&2
  exit 1
fi

npm ci --silent
node original.mjs
cargo build --quiet --release --locked --manifest-path recommend/Cargo.toml
(cd ../tools && blood build rank.cli.main -o ../parity/out/rank)
node compare.mjs "$jsc" out/rank recommend/target/release/recommend-reference
