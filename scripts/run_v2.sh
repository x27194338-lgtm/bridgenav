#!/usr/bin/env bash
# v2 experiment suite (theory of consecutive openings).   bash scripts/run_v2.sh [n_workers|auto] [steps...]
#   steps (default: all, in this order): indices spacing crossflow lookahead site aggregate
# Independent of the v1 suite (scripts/run_all.sh): outputs go to results/v2/. Resumable: re-running
# the same command skips finished cases and retries failed ones.
# Progress logs: results/v2/logs/<step>.log    Tables and figures: results/v2/summary/
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1   # one thread per worker
W=${1:-auto}
[ "$W" = auto ] && W=$(python scripts/auto_workers.py)
shift || true
STEPS=${*:-indices spacing crossflow lookahead site aggregate}
mkdir -p results/v2/logs
python scripts/v2_prepare_data.py > /dev/null
echo "workers: $W   steps: $STEPS   commit: $(git rev-parse --short HEAD 2>/dev/null || echo n/a)"
for s in $STEPS; do
  echo "=== $s  $(date)"
  case $s in
    indices)   for v in gms kvlcc2; do python experiments/v2/repositioning_time.py --vessel "$v" \
                      --out "results/v2/tS_$v.json" 2>&1 | tee -a results/v2/logs/indices.log; done ;;
    spacing)   python experiments/v2/run_spacing.py   --config experiments/configs/v2/spacing.yaml \
                      --out results/v2/spacing   --workers "$W" 2>&1 | tee -a results/v2/logs/spacing.log ;;
    crossflow) python experiments/v2/run_spacing.py   --config experiments/configs/v2/crossflow.yaml \
                      --out results/v2/crossflow --workers "$W" 2>&1 | tee -a results/v2/logs/crossflow.log ;;
    lookahead) python experiments/v2/run_lookahead.py --config experiments/configs/v2/lookahead.yaml \
                      --out results/v2/lookahead --workers "$W" 2>&1 | tee -a results/v2/logs/lookahead.log ;;
    site)      python experiments/v2/run_site.py      --config experiments/configs/v2/site.yaml \
                      --out results/v2/site      --workers "$W" 2>&1 | tee -a results/v2/logs/site.log ;;
    aggregate) python experiments/v2/aggregate_v2.py --root results/v2 --out results/v2/summary --tS-dir results/v2 --check \
                      2>&1 | tee -a results/v2/logs/aggregate.log ;;
    *) echo "unknown step: $s"; exit 2 ;;
  esac
done
echo "=== done $(date). Pack the results with: bash scripts/pack_results.sh"
