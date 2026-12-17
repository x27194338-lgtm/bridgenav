#!/usr/bin/env bash
# Pre-flight check of the v2 suite (~20-40 min wall with >= 8 cores): every value of every grid
# dimension once (--cover) with one Monte Carlo run and short planner iterations, then aggregation
# + check (exit 1 on failure). Outputs: results/v2/smoke/.   Usage: bash scripts/smoke_v2.sh [n_workers] [--theory]
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
W=${1:-$(python scripts/auto_workers.py)}
OUT=results/v2/smoke
C=experiments/configs/v2
mkdir -p "$OUT"
python scripts/v2_prepare_data.py
python experiments/v2/calib_current_uncertainty.py > "$OUT/rcp_calib.log" 2>&1      # results/v2/calib_current.json
S1="--cover --set n_mc=1 --set iters=3 --workers $W"
python experiments/v2/run_rcp_bench.py --config $C/rcp_diag.yaml        --out "$OUT/rcp_diag"        $S1 2>&1 | tee "$OUT/rcp_diag.log"
python experiments/v2/run_rcp_bench.py --config $C/rcp_bench.yaml       --out "$OUT/rcp_bench"       $S1 2>&1 | tee "$OUT/rcp_bench.log"
python experiments/v2/run_rcp_bench.py --config $C/rcp_bench_extra.yaml --out "$OUT/rcp_bench_extra" $S1 2>&1 | tee "$OUT/rcp_extra.log"
python experiments/v2/run_rcp_bench.py --config $C/rcp_robust.yaml      --out "$OUT/rcp_robust"      $S1 2>&1 | tee "$OUT/rcp_robust.log"
python experiments/v2/run_rcp_site.py  --config $C/rcp_site.yaml        --out "$OUT/rcp_site"        $S1 2>&1 | tee "$OUT/rcp_site.log"
python experiments/v2/run_rcp_site.py  --config $C/rcp_site_swap.yaml   --out "$OUT/rcp_site_swap"   $S1 2>&1 | tee "$OUT/rcp_swap.log"
python experiments/v2/run_rcp_semireal.py --config $C/rcp_semireal.yaml --out "$OUT/rcp_semireal"    $S1 2>&1 | tee "$OUT/rcp_semireal.log"
python experiments/v2/aggregate_rcp.py --root "$OUT" --out "$OUT/rcp_summary" --check --smoke
if [ "${2:-}" = "--theory" ]; then
  for v in gms kvlcc2; do python experiments/v2/repositioning_time.py --vessel "$v" --out "$OUT/tS_$v.json"; done
  python experiments/v2/run_spacing.py   --config $C/spacing.yaml   --out "$OUT/spacing"   --cover --workers "$W" 2>&1 | tee "$OUT/spacing.log"
  python experiments/v2/run_spacing.py   --config $C/crossflow.yaml --out "$OUT/crossflow" --cover --workers "$W" 2>&1 | tee "$OUT/crossflow.log"
  python experiments/v2/run_lookahead.py --config $C/lookahead.yaml --out "$OUT/lookahead" --cover --set n_mc=1 --workers "$W" 2>&1 | tee "$OUT/lookahead.log"
  python experiments/v2/run_site.py      --config $C/site.yaml      --out "$OUT/site" --cover --set n_mc=1 --set n_mc_rh=0 --workers "$W" 2>&1 | tee "$OUT/site.log"
  python experiments/v2/aggregate_v2.py --root "$OUT" --out "$OUT/summary" --tS-dir "$OUT" --check
fi
echo "v2 smoke test passed. Next: bash scripts/run_v2.sh (inside tmux/screen or with nohup)"
