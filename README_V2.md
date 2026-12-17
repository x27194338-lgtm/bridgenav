# v2: risk-calibrated passage planning through consecutive bridge openings

Branch `research/v2`. The v1 suite (tag `v1-server-run`, branch `main`) is unchanged. v2 contributes
**risk-calibrated passage planning (RCP)**: the passage is planned as a nominal trajectory TOGETHER
with the feedback policy that executes it (TV-LQR tracking plus an optimised causal feedback on the
current errors the vessel measures on its way), maximising the clearance kept with a prescribed
probability under a stochastic model of the current error. A closed-form, linearised closed-loop
risk model (src/bridgenav/stochlin.py) makes the problem a sequence of second-order cone programs
(src/bridgenav/policyopt.py, src/bridgenav/rcp.py). Method and evidence: notes/v2_method.md,
research record: notes/v2_research_log.md, manuscript: `paper/`.

Navigators (experiments/v2/run_rcp_bench.py): ILOS; V1 (nominal max-min plan, NLP) with the TV-LQR tracker and the
remedies V1-LQI, V1-STIFF, V1-RH; three independent competitors with the same information as RCP: LQG (H2-optimal
feedback on the measured current), RH-CE (certainty-equivalent NMPC: re-planning with the current corrected by the
on-board GP estimate, src/bridgenav/mpcce.py) and HFB (risk-optimal feedback on purified state history, no current
sensor); ablations POL (V1 plan + risk-optimal current feedback), RCP0 (nominal SCP plan), POL0 (two-step: RCP0 plan,
then policy), CCP (chance-constrained plan, tracker only) and RCP (joint plan + policy).

| Step | Script / config | Purpose | Cases | Est. cost |
|---|---|---|---|---|
| rcp_calib | `experiments/v2/calib_current_uncertainty.py` | current-error statistics (pooled and leave-one-survey-out) from the three St. Louis surveys -> `results/v2/calib_current.json` (needed by rcp_site, rcp_swap, rcp_semireal) | - | ~1 min |
| rcp_diag | `experiments/v2/run_rcp_bench.py`, `rcp_diag.yaml` | why nominal plans fail: V1 under each component of the calibrated current error, 100 runs each | 48 | ~1 core-h |
| rcp_bench | same runner, `rcp_bench.yaml` | 24 synthetic scenes (2 hulls x 3 spacings x 4 currents) x 11 navigators, 100 paired runs each | 1056 | ~17 core-h |
| rcp_extra | same runner, `rcp_bench_extra.yaml` | GMS, D = 2L and 3L: RCP at z = 1, 3 (100 runs); re-planning V1-RH and RH-CE (25 runs; ~1-2 min per run) | 80 | ~13 core-h |
| rcp_robust | same runner, `rcp_robust.yaml` | truth differs from the planner's model, sensors, speed-log bias or rudder (11 truths) x 3 currents x 5 navigators | 660 | ~7 core-h |
| rcp_site | `experiments/v2/run_rcp_site.py`, `rcp_site.yaml` | St. Louis, three measured surveys, statistical current error, per-bridge clearances | 315 | ~16 core-h |
| rcp_swap | same runner, `rcp_site_swap.yaml` | St. Louis, REAL mismatch: plan with one survey, sail in another (12 configurations) | 84 | ~6 core-h |
| rcp_semireal | `experiments/v2/run_rcp_semireal.py`, `rcp_semireal.yaml` | measured survey-to-survey errors in tight two-bridge geometry (2 geometries x known/uncertain discharge x 48 configurations) | 1728 | ~28 core-h |
| rcp_figs | `fig_rcp_anatomy.py`, `fig_schematics.py`, `fig_site.py`, `fig_rcp_site.py` | illustration figures (a few plans and simulations; after rcp_swap) | - | minutes |
| rcp_aggregate | `experiments/v2/check_complete.py`, `experiments/v2/aggregate_rcp.py` | completeness check (fails if any case is missing or failed), tables, figures, `rcp_macros.tex` | - | minutes |

Total about 85-90 core-hours (3-4 h with 32 workers; ~2 GB RAM per worker, up to ~3 GB while a worker designs the
history-feedback policy (HFB) of a KVLCC2 scene, which happens once per scene). Plans are computed once per scene and
shared by the navigators and workers through `<out>/plans/` (lock files; safe to resume).

Protocol: a run fails on contact with a pier or closed span, grounding, or an unfinished passage; a navigator whose
planner returns no plan fails every run of the scene; no scene is excluded from pooled rates (infeasible scenes are only
flagged); navigators are compared by exact McNemar tests on paired runs (Holm-adjusted); in the swap and measured-error
experiments the configuration is the statistical unit. `rcp_aggregate` refuses incomplete results.
Optional theory steps of the earlier v2 direction (`indices spacing crossflow lookahead site
aggregate`, ~70 core-h) are kept for the supporting analysis; they are not needed for the main
results.

## Running on the server

**Do not run the experiment package of commit 327075d** (superseded after a critical review: failure definition,
planning-failure handling, completeness check, error model, baselines). If a run from that commit was started,
stop it and delete `results/v2/rcp_*` before running the current package. (The aggregation uses only the cases
of the current configurations and ignores other records, but a clean start avoids any doubt.)

Use a **separate clone or worktree** for v2. Do not switch the branch of the checkout in which the v1
suite is running: its runner starts a new Python process per case, so those cases would import v2 code.

```bash
# next to the v1 checkout (same remote)
git -C bridgenav fetch origin
git -C bridgenav worktree add ../bridgenav-v2 research/v2     # or: git clone -b research/v2 <url> bridgenav-v2
cd ../bridgenav-v2
bash scripts/setup_env.sh        # same pinned environment as v1 (its own .venv)
bash scripts/smoke_v2.sh         # ~20-40 min; must end with "CHECK PASSED"
tmux new -s bridgenav-v2
bash scripts/run_v2.sh           # main (RCP) steps; resumable (re-run the same command after an interruption)
bash scripts/pack_results.sh     # results_<host>_<date>.tgz -> send it back
```

Run single steps with `bash scripts/run_v2.sh auto rcp_site` (main steps: rcp_calib rcp_diag rcp_bench rcp_extra rcp_robust
rcp_site rcp_swap rcp_figs rcp_aggregate; theory steps: indices spacing crossflow lookahead site aggregate) or
choose the worker count: `bash scripts/run_v2.sh 32`. `setup_env.sh` installs the two new
dependencies (cvxpy, clarabel) into the v2 environment.

Inputs: the 2016 USGS survey is bundled (data/usgs_stl_2016, checksums in data/bundled_manifest.json);
`scripts/v2_prepare_data.py` converts it to the 2020/2024 column layout (run automatically).

### Additions after the V2 analysis (run in the same v2 checkout, after the V2 results)
The V2 results (`results/v2/rcp_*`, committed as `9ce131d`) and their plan caches (`results/v2/*/plans`,
on the server only) must be in place. The additions link their plan caches to those of `rcp_bench` and
`rcp_semireal`, so every new navigator is paired run by run with the V2 navigators. If the caches were
deleted, the plans are recomputed; they are deterministic and give the same runs.

```bash
cd ../bridgenav-v2 && git pull               # the commit after 9ce131d
bash scripts/setup_env.sh                    # no new dependencies; refreshes the editable install
bash scripts/run_v2_info.sh smoke            # pre-flight (every grid value once); must end with "smoke ... passed"
tmux new -s bridgenav-v2-info
bash scripts/run_v2_info.sh                  # about 50 core-h; resumable; ends with "AGGREGATE OK"
bash scripts/pack_results.sh                 # results_<host>_<date>.tgz -> send it back
```

Steps: `info_bench info_robust sensor prior envelope envelope_width reserve info_semireal analytic
info_aggregate`. For example `bash scripts/run_v2_info.sh 32 envelope` runs one step with 32 workers.
Fused designs on the tanker need about 3 GB per worker; the `analytic` step uses at most 8 workers
(`W_ANALYTIC=4 bash scripts/run_v2_info.sh 32 analytic` lowers it). Report:
`results/v2/info_summary/info_report.md`. Design and analysis plan: `manuscript/experiments.md`.

### Follow-ups after the additions (same checkout, after the additions' results)
Two follow-ups from `notes/v2_info_results_analysis.md` (section 6), with the analysis plan fixed in
`manuscript/experiments.md`, section E.
- **A between-bridge term in the error model (M1, M2).** The St. Louis direction error varies along the reach
  (200 m correlation length) instead of being one rotation of the flow. M1 re-runs the real-error benchmark
  with it; M2 tests it in the synthetic benchmark.
- **Physical flows (H0, H1).** Shallow-water solutions of a two-bridge reach with piers across the river
  (ANUGA, open source) replace the planner's own error model as the source of truth. The passage is planned
  on the forecast solution and sailed in each of 12 ensemble members (discharge, inflow distribution,
  roughness).

New dependency: `anuga` and its requirements (pinned in `requirements.txt`), so re-run the setup first. Their prebuilt
Linux wheels need glibc 2.28 or newer (Ubuntu 20.04+, RHEL 8+). On older systems pip compiles meshpy and netCDF4,
which needs a C++ compiler and the netCDF library. `setup_env.sh` stops with an error if that fails.

```bash
cd ../bridgenav-v2 && git pull
bash scripts/setup_env.sh                        # installs anuga 4.2.0 (+ meshpy, netCDF4, pymetis ...)
bash scripts/run_v2_followup.sh smoke            # pre-flight, a few minutes; must end with "smoke ... passed"
tmux new -s bridgenav-v2-followup
bash scripts/run_v2_followup.sh                  # about 80 core-h; resumable; ends with "AGGREGATE OK"
bash scripts/pack_results.sh
```

Steps: `calib_rot semireal_mid mid_synth hydro_fields hydro_nav followup_aggregate`. Rough costs:
- M1 about 30 core-h (1,344 cases);
- M2 about 10 (180 cases);
- the 39 flow solutions about 20 (about 30 single-core minutes each, 200–500 MB);
- H1 about 22 (432 cases, of which RH-CE about 10).

`hydro_nav` needs all of `hydro_fields`. Report: `results/v2/followup_summary/followup_report.md`. The flow
fields (`results/v2/hydro_fields/fields/*.npz`, about 15 MB) are part of the results and are packed.

## Outputs
- `results/v2/<step>/results.jsonl` (one record per case), `run_info.json` (provenance),
  `results/v2/<step>/plans/` (cached plans and policies).
- `results/v2/rcp_summary/`: figures (PDF/PNG), tables (CSV/LaTeX), `rcp_report.json`, `rcp_macros.tex`.
- Theory steps: `results/v2/summary/` (`summary_v2.json`, `results_macros.tex`).
- Build the manuscript with the final numbers: `python scripts/build_paper.py --summary results/v2/rcp_summary`
  (numbers still missing from the summary are printed as red placeholders and listed as pending).

## Notes
- Theory steps only: strong opposing currents (U_c/U = -0.6) produce ferry-glide plans (ground speed near zero); they are
  valid but their certificates are weak; `min_ground_speed` is recorded per case and the analysis
  treats them separately.
- Bug fix relative to v1 (src/bridgenav/currents_path.py): projection of positions onto the path in
  the St. Louis current field could use a stale warm start; effect on v1 results measured to be
  negligible (< 2 cm on certificates), see notes/v2_research_log.md.
