#!/usr/bin/env bash
# Follow-ups after the analysis of the V2 additions (notes/v2_info_results_analysis.md, section 6).
#   bash scripts/run_v2_followup.sh smoke [n_workers]           pre-flight: every grid value once, 1 run, short SCP
#   bash scripts/run_v2_followup.sh [n_workers|auto] [steps...]  full run (resumable: re-run to resume/retry)
# Steps (default order):
#   calib_rot      along-channel scale of the direction error from the St. Louis surveys (calib_rotation.json;
#                  also re-creates calib_current.json if it is missing)                          about a minute
#   semireal_mid   M1: real survey errors, 7 navigators with the mid-scale error model          1344 cases x 10
#   mid_synth      M2: synthetic mid-scale truth / planner, GMS D3, 5 navigators                 180 cases x 25
#   hydro_fields   H0: shallow-water (ANUGA) flow ensembles of the two-bridge reach (see hydro step notes)
#   hydro_nav      H1: navigation in the physical flows, planner on the forecast solution
#   followup_aggregate  completeness check + report results/v2/followup_summary/followup_report.md
# PAIRING: M1 shares rcp_semireal's configurations, seeds and plan cache (V1 plans reused); M2 shares rcp_bench's
# plan cache and seeds (the V2 planner's plans are reused; the mid-scale planner gets new plans). Every comparison
# with V2 is run by run; the report lists the share of reused plans. A failed flow solution stops the script
# before navigation; the report checks completeness case by case and exits 1 if anything is missing.
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
B=experiments/v2/run_rcp_bench.py
SR=experiments/v2/run_rcp_semireal.py
H=experiments/v2/run_rcp_hydro.py
C=experiments/configs/v2
calib() {
  [ -f results/v2/calib_current.json ] || python experiments/v2/calib_current_uncertainty.py
  python experiments/v2/calib_rotation_scale.py
}
if [ "${1:-}" = smoke ]; then
  W=${2:-$(python scripts/auto_workers.py)}
  OUT=results/v2/smoke_followup
  mkdir -p "$OUT"
  calib 2>&1 | tee "$OUT/calib_rot.log"
  S1="--cover --set n_mc=1 --set iters=3 --workers $W"
  python $SR --config $C/rcp_semireal_mid.yaml --out "$OUT/rcp_semireal_mid" $S1 2>&1 | tee "$OUT/rcp_semireal_mid.log"
  python $B --config $C/rcp_mid_synth.yaml --out "$OUT/rcp_mid_synth" $S1 2>&1 | tee "$OUT/rcp_mid_synth.log"
  python experiments/v2/hydro_fields.py --config $C/hydro_fields.yaml --out "$OUT/hydro_fields" --smoke --workers "$W" \
    2>&1 | tee "$OUT/hydro_fields.log"
  python $H --config $C/rcp_hydro.yaml --out "$OUT/rcp_hydro" --fields "$OUT/hydro_fields" $S1 --set n_mc_rh=1 \
    --set scenario=down_040 --set member=m00 2>&1 | tee "$OUT/rcp_hydro.log"
  python experiments/v2/aggregate_followup.py --root "$OUT" --v2 results/v2 --out "$OUT/followup_summary" --smoke
  echo "smoke of the follow-ups passed. Next: bash scripts/run_v2_followup.sh (inside tmux/screen or with nohup)"
  exit 0
fi
W=${1:-auto}
[ "$W" = auto ] && W=$(python scripts/auto_workers.py)
shift || true
STEPS=${*:-calib_rot semireal_mid mid_synth hydro_fields hydro_nav followup_aggregate}
mkdir -p results/v2/logs
link_plans() {     # $1: new experiment folder, $2: V2 folder whose plan cache it shares
  mkdir -p "results/v2/$1"
  if [ ! -e "results/v2/$1/plans" ]; then
    mkdir -p "results/v2/$2/plans"
    ln -s "../$2/plans" "results/v2/$1/plans"
  fi
}
echo "workers: $W   steps: $STEPS   commit: $(git rev-parse --short HEAD 2>/dev/null || echo n/a)"
for s in $STEPS; do
  echo "=== $s  $(date)"
  case $s in
    calib_rot)     calib 2>&1 | tee -a results/v2/logs/calib_rot.log ;;
    semireal_mid)  link_plans rcp_semireal_mid rcp_semireal
                   python $SR --config $C/rcp_semireal_mid.yaml --out results/v2/rcp_semireal_mid --workers "$W" \
                     2>&1 | tee -a results/v2/logs/rcp_semireal_mid.log ;;
    mid_synth)     link_plans rcp_mid_synth rcp_bench
                   python $B --config $C/rcp_mid_synth.yaml --out results/v2/rcp_mid_synth --workers "$W" \
                     2>&1 | tee -a results/v2/logs/rcp_mid_synth.log ;;
    hydro_fields)  python experiments/v2/hydro_fields.py --config $C/hydro_fields.yaml --out results/v2/hydro_fields \
                     --workers "$W" 2>&1 | tee -a results/v2/logs/hydro_fields.log ;;
    hydro_nav)     python $H --config $C/rcp_hydro.yaml --out results/v2/rcp_hydro --fields results/v2/hydro_fields \
                     --workers "$W" 2>&1 | tee -a results/v2/logs/rcp_hydro.log ;;
    followup_aggregate) python experiments/v2/aggregate_followup.py --root results/v2 --v2 results/v2 \
                     --out results/v2/followup_summary --check 2>&1 | tee -a results/v2/logs/followup_aggregate.log ;;
    *) echo "unknown step: $s"; exit 2 ;;
  esac
done
echo "=== done $(date). Pack the results with: bash scripts/pack_results.sh"
