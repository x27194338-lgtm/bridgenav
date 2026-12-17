#!/usr/bin/env bash
# Additions to the v2 suite after the V2 analysis (run after the V2 results are in results/v2/).
#   bash scripts/run_v2_info.sh smoke [n_workers]          pre-flight: every grid value once, 1 run, short SCP
#   bash scripts/run_v2_info.sh [n_workers|auto] [steps...] full run (resumable: re-run to resume/retry)
# Steps (default order; about 50 core-h in total, see manuscript/experiments.md):
#   info_bench     FUS-RCP, HIST-RCP, FUS-V1, CC-LQG on the 24 synthetic scenes               384 cases
#   info_robust    FUS-RCP, HIST-RCP, CC-LQG under the 11 mis-specified truths                 396 cases
#   sensor         speed-log error tiers x 8 navigators (+ RH-CE under the day-to-day tier)     483 cases
#   prior          FUS-RCP with a calibrated-log and a conservative log-error prior              96 cases
#   envelope       following current 0.5-0.95 U x 9 navigators (+ RH-CE, 25 runs per point)     259 cases
#   envelope_width opening width 3-5 B at Uc = 0.8 U x 7 navigators                            112 cases
#   reserve        rudder reserve z_d = 4 for RCP and FUS-RCP on the tanker's downbound scenes    48 cases
#   info_semireal  FUS-RCP, HIST-RCP, CC-LQG against real survey-to-survey errors              576 cases
#   analytic       closed-form study on all 24 scenes + the envelope scenes: variance decomposition,
#                  value of information, bias sensitivity (no simulation; needs the plans above)
#   info_aggregate completeness check of the additions + the claim-organised report (exit 1 if incomplete)
# PAIRING: every synthetic addition shares the plan cache of rcp_bench (plans/ is a link to
# results/v2/rcp_bench/plans; the semireal additions link to rcp_semireal/plans). The V1, RCP0 and RCP plans are
# therefore exactly those of the V2 runs, and the seeds (scene key + run index) coincide: comparisons with the V2
# navigators are run-by-run. If a V2 plan cache is missing, plans are recomputed (deterministic: identical).
# Memory: fused designs on the tanker take about 3 GB per worker; use fewer workers for analytic (W_ANALYTIC).
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
B=experiments/v2/run_rcp_bench.py
SR=experiments/v2/run_rcp_semireal.py
C=experiments/configs/v2
if [ "${1:-}" = smoke ]; then
  W=${2:-$(python scripts/auto_workers.py)}
  OUT=results/v2/smoke_info
  mkdir -p "$OUT"
  S1="--cover --set n_mc=1 --set iters=3 --workers $W"
  for e in rcp_info_bench rcp_info_robust rcp_sensor rcp_prior rcp_envelope rcp_envelope_width rcp_reserve; do
    python $B --config $C/$e.yaml --out "$OUT/$e" $S1 2>&1 | tee "$OUT/$e.log"
  done
  python $SR --config $C/rcp_info_semireal.yaml --out "$OUT/rcp_info_semireal" $S1 2>&1 | tee "$OUT/rcp_info_semireal.log"
  python experiments/v2/check_complete.py --root "$OUT" --set info --smoke
  python experiments/v2/aggregate_info.py --root results/v2 --add "$OUT" --out "$OUT/info_summary" --smoke
  echo "smoke of the additions passed. Next: bash scripts/run_v2_info.sh (inside tmux/screen or with nohup)"
  exit 0
fi
W=${1:-auto}
[ "$W" = auto ] && W=$(python scripts/auto_workers.py)
shift || true
WA=${W_ANALYTIC:-$(( W > 8 ? 8 : W ))}
STEPS=${*:-info_bench info_robust sensor prior envelope envelope_width reserve info_semireal analytic info_aggregate}
mkdir -p results/v2/logs
link_plans() {     # $1: new experiment folder, $2: V2 folder whose plan cache it shares
  mkdir -p "results/v2/$1"
  if [ ! -e "results/v2/$1/plans" ]; then
    mkdir -p "results/v2/$2/plans"
    ln -s "../$2/plans" "results/v2/$1/plans"
  fi
}
run_bench() {      # $1: experiment (config name = results folder)
  link_plans "$1" rcp_bench
  python $B --config "$C/$1.yaml" --out "results/v2/$1" --workers "$W" 2>&1 | tee -a "results/v2/logs/$1.log"
}
echo "workers: $W (analytic: $WA)   steps: $STEPS   commit: $(git rev-parse --short HEAD 2>/dev/null || echo n/a)"
for s in $STEPS; do
  echo "=== $s  $(date)"
  case $s in
    info_bench)     run_bench rcp_info_bench ;;
    info_robust)    run_bench rcp_info_robust ;;
    sensor)         run_bench rcp_sensor ;;
    prior)          run_bench rcp_prior ;;
    envelope)       run_bench rcp_envelope ;;
    envelope_width) run_bench rcp_envelope_width ;;
    reserve)        run_bench rcp_reserve ;;
    info_semireal)  link_plans rcp_info_semireal rcp_semireal
                    python $SR --config $C/rcp_info_semireal.yaml --out results/v2/rcp_info_semireal --workers "$W" \
                      2>&1 | tee -a results/v2/logs/rcp_info_semireal.log ;;
    analytic)       link_plans rcp_info_analytic rcp_bench
                    python experiments/v2/info_value.py --out results/v2/rcp_info_analytic --set bench --light --workers "$WA" \
                      2>&1 | tee -a results/v2/logs/analytic.log
                    python experiments/v2/info_value.py --out results/v2/rcp_info_analytic --set envelope --light --workers "$WA" \
                      2>&1 | tee -a results/v2/logs/analytic.log
                    python experiments/v2/mechanism_decomp.py --out results/v2/rcp_info_analytic --set bench \
                      2>&1 | tee -a results/v2/logs/analytic.log ;;
    info_aggregate) python experiments/v2/aggregate_info.py --root results/v2 --out results/v2/info_summary --check \
                      2>&1 | tee -a results/v2/logs/info_aggregate.log ;;
    *) echo "unknown step: $s"; exit 2 ;;
  esac
done
echo "=== done $(date). Pack the results with: bash scripts/pack_results.sh"
