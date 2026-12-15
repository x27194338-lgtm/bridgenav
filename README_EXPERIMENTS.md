# Passage planning through consecutive bridge openings — experiment guide

This repository contains the code, configurations and data scripts for the study
"Kinodynamic passage planning with a feasibility certificate for ships transiting consecutive,
misaligned bridge openings in non-uniform river currents". Everything needed to reproduce the
results runs on a standard Linux server; no GPU and no proprietary software are required.

## 1. Layout

```
src/bridgenav/        library
  mmg.py              MMG standard model (Yasukawa & Yoshimura 2015), KVLCC2 coefficients
  abkowitz.py         inland vessel (Yang & el Moctar 2024, "GMS-like"), shallow-water corrections
  vessels.py          uniform vessel interface (KVLCC2-form full scale, GMS)
  pathref.py          reference path (sailing line) in arc length
  currents*.py        analytic, gridded and path-coordinate (measured) current fields
  planner.py          spatial-domain max-min clearance OCP (the proposed planner)
  certify.py          a-posteriori certificate: exact re-simulation + continuous-time clearance bound
  bounds.py           outer bound (kinematic relaxation, conservative DP): proofs of infeasibility
  sdist.py            exact signed distance between convex polygons (vectorised)
  closedloop.py       simulator, ILOS autopilot, TV-LQR plan tracker
  rh.py               receding-horizon planners (RH-kL, full-horizon OURS-RH, BLIND-RH)
  uncertainty.py      Monte Carlo current perturbations
  scenes.py           synthetic two-bridge scenes (bridges closed outside the designated opening)
  realscene.py        Inland ENC (S-57) scene loader
  site_stlouis.py     St. Louis real case (IENC geometry + USGS ADCP currents)
  experiment.py       scenario builders, methods, closed-loop metrics
  runner.py           resumable parallel runner (multiprocessing, sharding)
experiments/
  configs/*.yaml      experiment grids (smoke_* = tiny local tests)
  run_margins.py      navigability-margin sweep (open loop)
  run_closedloop.py   closed-loop Monte Carlo comparison (synthetic)
  run_stlouis.py      real case (St. Louis harbour)
  aggregate.py        tables and figures
  e00, e02            verification of the vessel models (MMG vs paper; GMS vs pymaneuvering)
  dev/                development/diagnostic scripts (archive; not needed to reproduce results)
scripts/
  setup_env.sh        venv + pinned dependencies + bundled-data check + tests
  smoke.sh            pre-flight check (covering subset of every config, tiny Monte Carlo)
  run_all.sh          full suite (auto workers, logs in results/logs, resumable)
  check_results.py    failed cases, outcome counts, consistency flags (exit 1 on problems)
  pack_results.sh     archive of the results to share
  auto_workers.py     default number of workers
  download_data.py    verify the bundled data (default) or download the full public archives
data/                 bundled input data (see data/README.md)
tests/test_core.py    verification tests
notes/                research log, literature notes, decisions
```

## 2. Setup (once)

```bash
git clone <repository-url> bridgenav && cd bridgenav
bash scripts/setup_env.sh          # python3 >= 3.11; creates .venv, installs, verifies data, runs tests
```
`requirements.txt` pins every direct dependency; `requirements-optional.txt` (installed when git
and network access are available) adds the reference implementation used by one cross-check test.
The tests (10, ~1 min) check: MMG turning indices against the published values, the inland model
against the reference implementation (pymaneuvering), planner-model vs simulator consistency, a
small certified plan (and a current-blind plan that is NOT certified in the true current), exact
signed distances against shapely, the outer bound bracketing a certified margin and proving an
infeasible case, the Clopper-Pearson bound, symbolic vs numeric current evaluation and the analytic
current Jacobian. All must pass before running experiments.

Input data (public domain, 6.6 MB) are bundled in `data/` and verified against SHA-256 checksums
(`data/bundled_manifest.json`, `data/README.md`): USACE Inland ENC cell U37UM155 (St. Louis,
edition 102, update 1) and the USGS depth-averaged ADCP velocities at the I-55 (Poplar Street)
bridge, May 2024 (doi:10.5066/P14QYF7K) and August 2020 (doi:10.5066/P9F04JC5).
`python scripts/download_data.py --download` fetches the full public archives (optional).

## 3. Running the experiments

```bash
bash scripts/smoke.sh               # pre-flight: covering subset of every config, tiny Monte Carlo
bash scripts/run_all.sh [workers]   # full suite; or run the steps individually:
python experiments/run_margins.py    --config experiments/configs/margins.yaml    --out results/margins    --workers 32
python experiments/run_closedloop.py --config experiments/configs/closedloop.yaml --out results/closedloop --workers 32
python experiments/run_stlouis.py    --config experiments/configs/stlouis.yaml    --out results/stlouis    --workers 32
python experiments/aggregate.py --margins results/margins --closedloop results/closedloop \
       --stlouis results/stlouis --out results/summary
python scripts/check_results.py results/margins results/closedloop results/stlouis
```

Options common to all runners:
- `--workers N`: parallel processes (one fresh process per case; set `OMP_NUM_THREADS=1`).
  `python scripts/auto_workers.py` prints the default (cores - 1, at most one per 2 GB free RAM).
- `--shard i --nshards k`: static partition for job arrays (e.g., SLURM `--array=0-(k-1)` with
  `--shard $SLURM_ARRAY_TASK_ID --nshards k`); results go to `results_shard<i>.jsonl`; the
  aggregation reads all shards.
- `--cover`: run only a subset in which every value of every grid key occurs once (smoke test);
  `--set key=value`: override a parameter in every case (e.g. `--set n_mc=2`); `--limit n`.
- Resumable: finished case ids are skipped when a command is re-run; failed cases are retried.
  Long cases (replanning methods, KVLCC2) are scheduled first.
- `--jit`: compile NLPs with the system C compiler (experimental, not validated).
- Every output folder has `run_info.json` (config, overrides, git commit, Python and package versions).

Expected cost (single core, measured on an i5-9400F during development; a server core is
typically 1.5-2x faster). `scripts/smoke.sh` checks every config dimension in ~20-40 min first.

| Step | Cases | Per case (measured locally) | Total CPU |
|---|---|---|---|
| margins | 900 | GMS ~1.5 min (joint plan ~10 s, 4 certificates ~10 s, outer bound ~30 s, envelope ~25 s once per current field, sequential ~15 s, blind ~10 s); KVLCC2 ~2-3x | ~30-45 h |
| closedloop | 288 | plan-once methods ~1.5 min (plan + 51 runs); replanning methods with 11 runs: RH-2L ~3 min, RH-4L ~6 min, RH-8L ~10 min, OURS-RH / BLIND-RH ~12 min (GMS); KVLCC2 ~2-3x | ~40-50 h |
| stlouis | 96 | SAIL-ILOS ~3 min; OURS ~10-15 min (plan, envelope, certificate, outer bound, 51 runs); BLIND ~5 min; replanning methods (6 runs): RH-4L ~15 min, RH-8L ~30 min, OURS-RH ~1 h (longer upbound) | ~30-45 h |

Peak memory per worker: ~0.6-1.6 GB (larger for the 4-bridge real case). With 32 workers,
plan for 48 GB RAM or reduce `--workers`. The replanning cases dominate the wall time: if the
budget is tight, reduce `n_mc_rh` in the configs (the nominal run and the paired clearance
differences carry most of the evidence) or run the closed-loop steps with `--shard/--nshards`.

## 4. Outputs

Each case writes one JSON line to `results/<step>/results.jsonl`:
`{"id", "case": {parameters}, "ok", "result": {...}, "wall"}` (errors are recorded with a trace).
- margins: `joint` (NLP margins, per-start table, `cert1`/`cert2` certificates of the max-margin and
  executable trajectories, `m_lo`, `status`), `outer` (`m_hi` and diagnostics), `gap` = m_hi - m_lo,
  `sequential` and `blind` (each certified in the true current), consistency flags
  `bound_violation` and `envelope_violation`, and the envelope (Assumption A) used.
- closedloop / stlouis: plan record with certificate and status (plan-based methods), outer bound
  (St. Louis, method OURS), nominal closed-loop run (with the full replanning log for RH methods)
  and Monte Carlo runs (min clearance, contact, bank clearance and grounding, rudder use, time,
  replanning summary; failure = contact or grounding). Seeds are
  derived from the scenario id: methods see identical perturbations (paired comparison).

`aggregate.py` writes:
- `margins.csv`, `margins_status_by_condition.csv`, `margins_consistency.json` (must report zero
  bound and envelope violations), navigability maps `map_<vessel>_w<width>.png` (green: certified,
  with m_lo; red: proven infeasible; grey: undetermined; second row: bracket width m_hi - m_lo),
  `asymmetry.csv`;
- `<step>_summary.csv` (contacts, groundings, failure rate with Wilson 95 % interval and exact
  one-sided Clopper-Pearson 95 % upper bound, clearance mean / 5th percentile / minimum, rudder use,
  plan status, replanning statistics),
  `<step>_paired_diff.csv` (paired bootstrap differences OURS - other and OURS-RH - other),
  `<step>_horizon.csv` (horizon study RH-kL vs OURS-RH).

## 5. Methods compared

| Name | Look-ahead | Replanning | Current model | Role |
|---|---|---|---|---|
| CL-ILOS / SAIL-ILOS | path through the opening centres / official IENC sailing line | - | none | practice-like autopilot (integral LOS + Nomoto-tuned PID) |
| OURS | full passage | no: plan once (certified), TV-LQR tracking | yes | proposed |
| OURS-LOS | full passage | no | yes | ablation: our path followed by ILOS |
| BLIND | full passage | no | no | current awareness (plan once) |
| BLIND-RH | full passage | every 1.5 L | no | current awareness with feedback |
| OURS-RH | full passage (shrinking) | every 1.5 L | yes | proposed planner with replanning; reference of the horizon study |
| RH-kL (k = 2, 4, 8) | k ship lengths | every 1.5 L | yes | strong current-aware NMPC baseline; differs from OURS-RH only in the look-ahead |
| sequential | window 1 (bridge 1), then window 2 | - | yes | (margins only) decoupled planning |

All planners share the ship model, the nominal current field, the exact hull with swept separation,
the 20 deg rudder reserve and the TV-LQR tracker. RH windows are warm-started from the shifted
previous plan plus two geometric starts (best kept), include openings within reach of the bow
beyond the window, and end in the same 15 deg terminal heading set as OURS. Their stage-2
(minimum-effort) solve also tracks the charted guide line through the opening centres with a small
weight (stage 2 keeps the stage-1 clearance within 0.5 m), as in practical NMPC. A replanning is also
triggered when the ship approaches the end of its current plan; if replanning keeps failing and no
plan covers the ship, the controller follows the reference path with ILOS until a plan is found.
Every replan is logged (status, predicted margin, CPU, fallbacks).

## 6. Interpreting the results (certificates and proofs)

Each planning problem gets one of four outcomes (`experiment.classify`):

| Outcome | Meaning | Status |
|---|---|---|
| CERTIFIED | the plan with its TV-LQR feedback (rudder <= 20 deg, rate-limited steering gear), simulated in the exact model, keeps clearance >= m_lo > 0 | proof of feasibility (up to the reported integration error) |
| PROVEN_INFEASIBLE | outer bound m_hi < 0 | proof of infeasibility under Assumption A (kinematic envelope) |
| NO_CERTIFICATE | the NLP converged, but its trajectory is not certified and m_hi >= 0 | undetermined: a statement about the algorithm |
| SOLVER_FAILURE | no multi-start converged and m_hi >= 0 | undetermined: a statement about the algorithm |

The exact max-min clearance satisfies m_lo <= m* <= m_hi. Never report undetermined cases as
infeasible. Assumption A (bounds on the speed, drift angle and rate of turn of a reference point
near the pivot point, from a battery of extreme manoeuvres in still water and in the scenario's
current field, with safety factors) is checked on every re-simulated trajectory; any violation,
and any certified trajectory exceeding m_hi, is flagged in `margins_consistency.json`.
Monte Carlo contact probabilities are conditional on the assumed current-perturbation model.
See `notes/certificate_and_baselines_review.md` for the derivations, the audit of the previous
version, and what the experiments can and cannot establish.

## 7. Notes and known limitations
- Vessel models: KVLCC2 (deep water, MMG, verified against the published simulations) and an
  inland motor cargo vessel (Abkowitz with depth corrections; implementation verified against
  pymaneuvering; rudder rate 5 deg/s assumed). Bank and pier hydrodynamic interaction forces are
  not modelled; piers enter through geometry and the current field. The footprint is the L x B
  rectangle (conservative).
- Current fields: depth-averaged; real case uses measured ADCP transects at the Poplar Street /
  MacArthur pair extended along the channel in path coordinates (leave-one-transect-out error
  0.12-0.19 m/s), scaled to represent other discharges.
- Certificates are nominal (exact model, nominal current); robustness is assessed by Monte Carlo.
- The outer bound drops yaw inertia; for short spacings with strong currents, and upbound against
  strong currents, the undetermined band can be wide (a tighter relaxation with a yaw-rate state is
  a possible extension). It resolves clearances up to 30 m (`cutoff`); at St. Louis (wide spans,
  certified margins ~74 m) it is uninformative (m_hi = inf) and the outcomes rest on the
  certificates.
- Open-loop replay of a plan (diagnostic only; the certificate includes the feedback) on the
  3.4 km St. Louis reach deviates ~5 m from the planned nodes downbound and diverges upbound
  (`plan_dev`, `plan_dev_spatial`), versus 4 mm in still water and 6 cm in a uniform current on
  the same reach: in the measured shear flow the open-loop ship dynamics amplify ~1e-6 differences
  between the planner's discretised model and the exact integration (heading error doubling every
  ~350 m). The certificate is computed on the replayed trajectory, so it is unaffected; in closed
  loop the tracker corrects it. (The simulator's current Jacobian is analytic and identical to the
  planner's; a finite-difference Jacobian of the projected field had doubled the drift.)
