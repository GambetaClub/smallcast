#!/bin/zsh
# Keypress-to-pixels benchmark of the running smallcast: fails when a scenario's p95 passes budget.json.
# Needs Accessibility and Screen Recording for the terminal running it; it drives the palette for ~8 min.
# The native floor: swiftc native-floor.swift, run it, then .build/e2e --target native (⌃⌥⌘Space).
set -eu
here=${0:A:h}
mkdir -p $here/.build
swiftc -O $here/e2e.swift -o $here/.build/e2e 2>/dev/null
$here/.build/e2e --target smallcast --runs ${RUNS:-50} --cold-runs ${COLD_RUNS:-0} --cold-idle 60 --out $here/.build/result.json
/usr/bin/python3 - $here/budget.json $here/.build/result.json <<'EOF'
import json, sys
budget = json.load(open(sys.argv[1]))
summary = json.load(open(sys.argv[2]))["summary"]
failed = False
for scenario, limit in sorted(budget.items()):
    if scenario not in summary:
        continue
    p95 = summary[scenario]["correct_p95"]
    ok = p95 <= limit
    failed |= not ok
    print(f"{'ok  ' if ok else 'FAIL'} {scenario:12} correct p95 {p95:6.1f} ms  budget {limit} ms")
sys.exit(1 if failed else 0)
EOF
