#!/bin/sh
set -eu
cd "$(dirname "$0")"
../../../old-app.sh
: "${BLOOD:=blood}"
: "${PYTHON:=python3}"
mkdir -p .build
(cd .. && "$BLOOD" build migrate.parity.main -o parity/.build/migrate)
(cd ../../store && "$BLOOD" build store.parity.main -o ../migrate/parity/.build/store)
cargo build --quiet --release --locked --manifest-path ../../store/parity/rust/Cargo.toml --target-dir .build/rust
exec "$PYTHON" parity.py .build/migrate .build/store .build/rust/release/parity "$@"
