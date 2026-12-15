#!/usr/bin/env bash
# Full experiment suite.   bash scripts/run_all.sh [n_workers|auto] [steps...]
#   steps (default: all, in this order): margins closedloop stlouis aggregate
# Resumable: re-running the same command skips finished cases and retries failed ones.
# Progress logs: results/logs/<step>.log    Tables and figures: results/summary/
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1   # one thread per worker
W=${1:-auto}
[ "$W" = auto ] && W=$(python scripts/auto_workers.py)
shift || true
STEPS=${*:-margins closedloop stlouis aggregate}
mkdir -p results/logs
echo "workers: $W   steps: $STEPS   commit: $(git rev-parse --short HEAD 2>/dev/null || echo n/a)"
for s in $STEPS; do
  echo "=== $s  $(date)"
  case $s in
    margins)    python experiments/run_margins.py    --config experiments/configs/margins.yaml \
                       --out results/margins    --workers "$W" 2>&1 | tee -a results/logs/margins.log ;;
    closedloop) python experiments/run_closedloop.py --config experiments/configs/closedloop.yaml \
                       --out results/closedloop --workers "$W" 2>&1 | tee -a results/logs/closedloop.log ;;
    stlouis)    python experiments/run_stlouis.py    --config experiments/configs/stlouis.yaml \
                       --out results/stlouis    --workers "$W" 2>&1 | tee -a results/logs/stlouis.log ;;
    aggregate)  python experiments/aggregate.py --margins results/margins --closedloop results/closedloop \
                       --stlouis results/stlouis --out results/summary > results/logs/aggregate.log 2>&1
                python scripts/check_results.py results/margins results/closedloop results/stlouis \
                       | tee -a results/logs/aggregate.log ;;
    *) echo "unknown step: $s"; exit 2 ;;
  esac
done
echo "=== done $(date). Pack the results with: bash scripts/pack_results.sh"
