#!/bin/sh
set -eu
exec "${PYTHON:-python3}" -I "$(dirname "$0")/compare.py" "$@"
