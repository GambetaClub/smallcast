#!/bin/sh
set -eu
cd "$(dirname "$0")"
../../../old-app.sh
: "${BLOOD:=blood}"
: "${PYTHON:=python3}"
mkdir -p .build
(cd .. && "$BLOOD" build backup.parity.main -o parity/.build/backup)
cargo build --quiet --release --locked --manifest-path rust/Cargo.toml
exec "$PYTHON" parity.py .build/backup rust/target/release/parity "$@"
