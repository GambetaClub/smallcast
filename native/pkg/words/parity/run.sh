#!/usr/bin/env bash
# Every text of the app is in the catalogue, in every language, and the right language is chosen.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
"${PYTHON:-python3}" -I "$here/check.py"
cd "$here/../../.."
"${BLOOD:-blood}" run words.parity.main
