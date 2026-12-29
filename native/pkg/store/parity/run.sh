#!/bin/sh
set -eu
cd "$(dirname "$0")"
../../../old-app.sh
: "${BLOOD:=blood}"
: "${PYTHON:=python3}"
mkdir -p .build
(cd .. && "$BLOOD" build store.parity.main -o parity/.build/store)
cargo build --quiet --release --locked --manifest-path rust/Cargo.toml
exec "$PYTHON" parity.py .build/store rust/target/release/parity "$@"
