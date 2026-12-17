#!/usr/bin/env bash
# Pack the results (raw JSON lines, run info, logs, summary tables and figures) into one archive;
# caches, plan caches (results/v2/*/plans) and smoke-test outputs are excluded.   bash scripts/pack_results.sh
set -euo pipefail
cd "$(dirname "$0")/.."
name="results_$(hostname -s 2>/dev/null || echo server)_$(date +%Y%m%d_%H%M).tgz"
tar czf "$name" --exclude='results/cache' --exclude='results/smoke' --exclude='results/v2/smoke' \
    --exclude='results/v2/smoke_info' --exclude='results/v2/smoke_followup' --exclude='results/v2/*/plans' \
    --exclude='results/v2_local' results
echo "wrote $name ($(du -h "$name" | cut -f1))"
