#!/bin/sh
set -eu
cd "$(dirname "$0")"
../../../old-app.sh
: "${BLOOD:=blood}"
: "${PYTHON:=python3}"
mkdir -p .build
(cd .. && "$BLOOD" build live.parity.main -o parity/.build/live)
cargo build --quiet --release --locked --manifest-path rust/Cargo.toml
exec "$PYTHON" parity.py .build/live rust/target/release/parity rust/target/release/standin "$@"
