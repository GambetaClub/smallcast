#!/bin/sh
set -eu
cd "$(dirname "$0")"
../../../old-app.sh
: "${BLOOD:=blood}"
export LC_ALL=en_US.UTF-8
mkdir -p .build
npm ci --silent
node bundle.mjs
cargo build --quiet --release --locked --manifest-path rust/Cargo.toml
(cd .. && "$BLOOD" pkg fetch && "$BLOOD" build launcher.parity.main -o parity/.build/launcher)
exec node parity.mjs .build/launcher rust/target/release/parity "$@"
