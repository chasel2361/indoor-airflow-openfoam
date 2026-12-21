#!/usr/bin/env bash
# Serial queue of independent four-rank cases. Existing checkpoint history is reused.
set -euo pipefail
cd "$(dirname "$0")/../.."
for name in "$@"; do
    case_dir="private/home/model/v3/runs/$name"
    test -f "$case_dir/criteria.json"
    echo "$(date -Iseconds) starting $name"
    .venv/bin/python -u scripts/model/monitor.py "$case_dir" --run --ranks 4 >> "$case_dir/monitor.log" 2>&1
    .venv/bin/python -c 'import json,sys; print(json.load(open(sys.argv[1]))[-1]["status"])' "$case_dir/report/history.json"
done
