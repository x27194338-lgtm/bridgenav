#!/usr/bin/env bash
# Pre-flight check of the v2 suite (~15-30 min wall with >= 8 cores): every value of every grid
# dimension once (--cover), tiny Monte Carlo counts, then aggregation + check (exit 1 on failure).
# Outputs: results/v2/smoke/.   Usage: bash scripts/smoke_v2.sh [n_workers]
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
W=${1:-$(python scripts/auto_workers.py)}
OUT=results/v2/smoke
mkdir -p "$OUT"
python scripts/v2_prepare_data.py
for v in gms kvlcc2; do python experiments/v2/repositioning_time.py --vessel "$v" --out "$OUT/tS_$v.json"; done
python experiments/v2/run_spacing.py   --config experiments/configs/v2/spacing.yaml   --out "$OUT/spacing" \
       --cover --workers "$W" 2>&1 | tee "$OUT/spacing.log"
python experiments/v2/run_spacing.py   --config experiments/configs/v2/crossflow.yaml --out "$OUT/crossflow" \
       --cover --workers "$W" 2>&1 | tee "$OUT/crossflow.log"
python experiments/v2/run_lookahead.py --config experiments/configs/v2/lookahead.yaml --out "$OUT/lookahead" \
       --cover --set n_mc=1 --workers "$W" 2>&1 | tee "$OUT/lookahead.log"
python experiments/v2/run_site.py      --config experiments/configs/v2/site.yaml      --out "$OUT/site" \
       --cover --set n_mc=1 --set n_mc_rh=0 --workers "$W" 2>&1 | tee "$OUT/site.log"
python experiments/v2/aggregate_v2.py --root "$OUT" --out "$OUT/summary" --tS-dir "$OUT" --check
echo "v2 smoke test passed. Next: bash scripts/run_v2.sh (inside tmux/screen or with nohup)"
