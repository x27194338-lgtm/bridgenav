#!/usr/bin/env bash
# v2 experiment suite.   bash scripts/run_v2.sh [n_workers|auto] [steps...]
#   main steps (default, in this order): rcp_calib rcp_diag rcp_bench rcp_extra rcp_robust rcp_site rcp_swap rcp_semireal rcp_figs rcp_aggregate
#     calibration of the current-error model from the three St. Louis surveys (about a minute; needed by
#     rcp_site, rcp_swap and rcp_semireal);
#     diagnosis of nominal plans; risk-calibrated passage planning (RCP) vs baselines: synthetic consecutive openings, risk level
#     and re-planning supplement, robustness to a mis-specified error model, St. Louis with
#     statistical and with real (survey-to-survey) current mismatch, measured mismatch in tight openings
#     (rcp_semireal), figures, completeness check and aggregation (rcp_aggregate fails if a case is missing).
#   theory steps (optional, supporting analysis): indices spacing crossflow lookahead site aggregate
# Independent of the v1 suite (scripts/run_all.sh): outputs go to results/v2/. Resumable: re-running
# the same command skips finished cases and retries failed ones.
# Progress logs: results/v2/logs/<step>.log    Tables and figures: results/v2/rcp_summary/ (+ summary/)
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1   # one thread per worker
W=${1:-auto}
[ "$W" = auto ] && W=$(python scripts/auto_workers.py)
shift || true
STEPS=${*:-rcp_calib rcp_diag rcp_bench rcp_extra rcp_robust rcp_site rcp_swap rcp_semireal rcp_figs rcp_aggregate}
mkdir -p results/v2/logs
python scripts/v2_prepare_data.py > /dev/null
echo "workers: $W   steps: $STEPS   commit: $(git rev-parse --short HEAD 2>/dev/null || echo n/a)"
B=experiments/v2/run_rcp_bench.py
S=experiments/v2/run_rcp_site.py
C=experiments/configs/v2
for s in $STEPS; do
  echo "=== $s  $(date)"
  case $s in
    rcp_calib)  python experiments/v2/calib_current_uncertainty.py 2>&1 | tee -a results/v2/logs/rcp_calib.log ;;
    rcp_diag)   python $B --config $C/rcp_diag.yaml        --out results/v2/rcp_diag        --workers "$W" 2>&1 | tee -a results/v2/logs/rcp_diag.log ;;
    rcp_bench)  python $B --config $C/rcp_bench.yaml       --out results/v2/rcp_bench       --workers "$W" 2>&1 | tee -a results/v2/logs/rcp_bench.log ;;
    rcp_extra)  python $B --config $C/rcp_bench_extra.yaml --out results/v2/rcp_bench_extra --workers "$W" 2>&1 | tee -a results/v2/logs/rcp_extra.log ;;
    rcp_robust) python $B --config $C/rcp_robust.yaml      --out results/v2/rcp_robust      --workers "$W" 2>&1 | tee -a results/v2/logs/rcp_robust.log ;;
    rcp_site)   python $S --config $C/rcp_site.yaml        --out results/v2/rcp_site        --workers "$W" 2>&1 | tee -a results/v2/logs/rcp_site.log ;;
    rcp_swap)   python $S --config $C/rcp_site_swap.yaml   --out results/v2/rcp_site_swap   --workers "$W" 2>&1 | tee -a results/v2/logs/rcp_swap.log ;;
    rcp_semireal) python experiments/v2/run_rcp_semireal.py --config $C/rcp_semireal.yaml --out results/v2/rcp_semireal \
                      --workers "$W" 2>&1 | tee -a results/v2/logs/rcp_semireal.log ;;
    rcp_figs)   mkdir -p results/v2/rcp_summary
                python experiments/v2/fig_rcp_anatomy.py --out results/v2/rcp_summary 2>&1 | tee -a results/v2/logs/rcp_figs.log
                python experiments/v2/fig_schematics.py  --out results/v2/rcp_summary 2>&1 | tee -a results/v2/logs/rcp_figs.log
                python experiments/v2/fig_site.py        --out results/v2/rcp_summary 2>&1 | tee -a results/v2/logs/rcp_figs.log
                python experiments/v2/fig_rcp_site.py --root results/v2 --out results/v2/rcp_summary 2>&1 | tee -a results/v2/logs/rcp_figs.log ;;
    rcp_aggregate) python experiments/v2/aggregate_rcp.py --root results/v2 --out results/v2/rcp_summary --check \
                      2>&1 | tee -a results/v2/logs/rcp_aggregate.log ;;
    indices)   for v in gms kvlcc2; do python experiments/v2/repositioning_time.py --vessel "$v" \
                      --out "results/v2/tS_$v.json" 2>&1 | tee -a results/v2/logs/indices.log; done ;;
    spacing)   python experiments/v2/run_spacing.py   --config $C/spacing.yaml   --out results/v2/spacing   --workers "$W" 2>&1 | tee -a results/v2/logs/spacing.log ;;
    crossflow) python experiments/v2/run_spacing.py   --config $C/crossflow.yaml --out results/v2/crossflow --workers "$W" 2>&1 | tee -a results/v2/logs/crossflow.log ;;
    lookahead) python experiments/v2/run_lookahead.py --config $C/lookahead.yaml --out results/v2/lookahead --workers "$W" 2>&1 | tee -a results/v2/logs/lookahead.log ;;
    site)      python experiments/v2/run_site.py      --config $C/site.yaml      --out results/v2/site      --workers "$W" 2>&1 | tee -a results/v2/logs/site.log ;;
    aggregate) python experiments/v2/aggregate_v2.py --root results/v2 --out results/v2/summary --tS-dir results/v2 --check \
                      2>&1 | tee -a results/v2/logs/aggregate.log ;;
    *) echo "unknown step: $s"; exit 2 ;;
  esac
done
echo "=== done $(date). Pack the results with: bash scripts/pack_results.sh"
