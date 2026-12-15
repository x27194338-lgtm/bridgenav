#!/usr/bin/env bash
# Pre-flight check of the full pipeline on the server (~20-40 min wall with >= 8 cores).
# For each production config it runs a small subset of cases in which every value of every grid
# dimension occurs at least once (--cover), with tiny Monte Carlo counts, then the aggregation and
# a results check. Exit status 1 if any case fails. Outputs: results/smoke/ (separate from the
# full results).   Usage: bash scripts/smoke.sh [n_workers]
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
W=${1:-$(python scripts/auto_workers.py)}
OUT=results/smoke
mkdir -p "$OUT"
python experiments/run_margins.py    --config experiments/configs/margins.yaml    --out "$OUT/margins" \
       --cover --workers "$W" 2>&1 | tee "$OUT/margins.log"
python experiments/run_closedloop.py --config experiments/configs/closedloop.yaml --out "$OUT/closedloop" \
       --cover --set n_mc=2 --set n_mc_rh=1 --workers "$W" 2>&1 | tee "$OUT/closedloop.log"
python experiments/run_stlouis.py    --config experiments/configs/stlouis.yaml    --out "$OUT/stlouis" \
       --cover --set n_mc=2 --set n_mc_rh=0 --workers "$W" 2>&1 | tee "$OUT/stlouis.log"
python experiments/aggregate.py --margins "$OUT/margins" --closedloop "$OUT/closedloop" \
       --stlouis "$OUT/stlouis" --out "$OUT/summary" > "$OUT/aggregate.log" 2>&1
python scripts/check_results.py "$OUT/margins" "$OUT/closedloop" "$OUT/stlouis"
echo "smoke test passed. Next: bash scripts/run_all.sh (inside tmux/screen or with nohup)"
