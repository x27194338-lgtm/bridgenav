# Experiment programme

One programme, organised by the claims of the paper (`paper.md`): the completed V2 suite plus a small number
of additions that close specific gaps. Every experiment supports a named claim. Supporting experiments are
kept, and none stands alone.

## 0. Evidence standards taken from the papers we studied
What made the three papers convincing, and how the programme meets each point:

| standard | example in the papers | our programme |
|---|---|---|
| Isolate each contribution with a factorial ablation | REVISE: baseline, robust-only, rewiring-only, full | factor map below: plan × feedback objective × information × bias awareness; every claim has a one-factor comparison |
| Validate components before the whole | Wang 2025: identification accuracy, then observer, then controller | error-model calibration (V2) → closed-form risk vs simulation (V2, L1) → policy design (prescient gap) → trackers (local runs reproduce the server exactly) → integrated passage |
| Sweep the method's own design parameters | Wang 2025: prediction and control horizons with timing; Zuo 2026: KDE bandwidth ±20 % | risk level z (V2), log-error prior (E2c), rudder reserve (E5), design CPU reported per navigator |
| Replicate conclusions under changed conditions | Zuo 2026: four seasons; REVISE: 20 seeds × 100 goals | 100 paired runs per scene, 24 scenes, 2 hulls, 11 mis-specified truths, 5 sensor tiers, real survey errors |
| Ground in real data | Zuo 2026: AIS; Wang 2025: real waterway | St. Louis surveys (calibration, real errors in tight openings, the real reach) |
| State downsides | REVISE: the robust objective costs plan cost | rudder use, saturation, under-prediction with real cross-regime errors, loop-plan nonlinearity |

## 1. Claims → experiments
| claim (paper) | completed (V2, server) | additions (on hold until launched) | local evidence so far |
|---|---|---|---|
| C1 mechanism: coherent errors cause the failures | rcp_diag | **A** closed-form variance decomposition on all scenes | L2 (5 scenes) |
| C2 anticipation removes most risk | rcp_bench, rcp_bench_extra | — | — |
| C3 allocation adds tail margin; tightening a fixed feedback does not | rcp_bench (LQG, POL, RCP) | **E1** CC-LQG on 24 scenes; **E3** envelope | L4 |
| C4 joint design = compatibility | rcp_bench (POL, POL0, RCP) | **E1** HIST-RCP, FUS-V1 vs FUS-RCP | L3 |
| C5 information quality decides robustness; fusion restores it | rcp_robust (log_bias) | **E2a** 11 truths, **E2b** sensor tiers (+ RH-CE), **E2c** design prior, **A** value of information | L1, L3 |
| C6 operating envelope | — | **E3** current sweep (+ RH-CE), **E3b** width sweep, **A** model-predicted envelope | L5 |
| C7 prediction and its limits | all V2 groups | all additions (predicted vs simulated per scene) | L1 |
| C8 real errors | rcp_semireal, rcp_site, rcp_site_swap | **E4** new navigators on real survey errors | — |
| C9 actuator limits | rcp_bench (tanker saturation) | **E5** rudder reserve z_d = 4 | — |

**Factor map** (one factor changed at a time → claim):

| plan | feedback | information | log bias modelled | navigator |
|---|---|---|---|---|
| V1 | tracker | — | — | V1 |
| V1 | H2 | current | no | LQG |
| V1 | risk | current | no | POL |
| V1 | risk | history | no | HFB |
| V1 | risk | fused | yes | FUS-V1 |
| RCP0 (open-loop risk) | tracker | — | — | RCP0, CCP |
| RCP0 | risk (frozen plan) | current | no | POL0 |
| plan tightened for H2 | H2 | current | no | CC-LQG |
| joint | risk | current | no | RCP |
| joint | risk | history | yes | HIST-RCP |
| joint | risk | fused | yes | FUS-RCP |
| re-planned (NMPC) | CE | current estimate | no | RH-CE |
| re-planned (NMPC) | CE | — | — | V1-RH |

**Gaps closed by the additions:**
- the stochastic-MPC class (tightening around a fixed feedback): CC-LQG;
- the mainstream estimate-and-compensate class at full power: RH-CE across the envelope and under the log error;
- sensitivity to the new method's own design choice (the log-error prior) and to the rudder reserve;
- a second difficulty axis (opening width);
- analytic mechanism and value-of-information results on all 24 scenes and both hulls instead of 5.

**Deliberately not added:**
- tube MPC (worst-case; argued in the related work);
- an observer-based NMPC variant (its information pattern is HFB's, its control is RH-CE's);
- more hulls;
- wind.

## A. Completed full-scale experiments (V2, server)
Code `8ab2c69`, results `9ce131d` on `research/v2` (3,971 cases, all complete; analysis
`notes/v2_results_analysis.md`; numbers `experiments/v2/analyse_v2_results.py`).

| group | design | size | headline |
|---|---|---|---|
| rcp_diag | V1 under each error component alone and all together; GMS D3, Uc/U ∈ {−0.3, 0.4, 0.8} | 48 × 25 runs | direction alone 34/100 failures at +0.8 (all: 48) |
| rcp_bench | 24 scenes (GMS, KVLCC2; D ∈ {2,3,4}L; Uc/U ∈ {−0.3, 0, 0.4, 0.8}; offset 0.5L; W = 4B) × 11 navigators × 100 paired runs | 1056 cases | feasible scenes: RCP 5/2300, POL0 16, LQG 27, HFB 37, POL 61, V1 193 |
| rcp_bench_extra | RCP z ∈ {1, 3}; V1-RH, RH-CE (25 runs); GMS D2/D3 | 80 | RH-CE 6/175 vs LQG 4, RCP 0 |
| rcp_robust | 11 mis-specified truths × GMS D3 × 3 currents × 5 navigators | 660 | RCP best in 10/11; log bias: RCP 65 % at +0.8 |
| rcp_semireal | real survey errors, tight synthetic openings, 192 configurations | 1728 × 10 runs | RCP 0.4 / 4.2 / 0 / 0 %; LQG 7.7 / 7.1 / 3.8 / 2.5 % |
| rcp_site, rcp_site_swap | St. Louis reach | 315 + 84 | no contacts by any navigator |

## B. Local studies (small scale; outputs in `results/v2_local/`; compact copies in `manuscript/evidence/`)
Plans are recomputed with the production settings. V1 and RCP runs reproduce the server's runs to the last
digit at the same seeds, so local runs are paired with V2.

| id | study | script | result |
|---|---|---|---|
| L1 | value and quality of information (closed form), 5 GMS scenes | `info_value.py` | closed form reproduces V2's log-bias simulation; FUS keeps RCP's margin (±0.15 m) and loses 0.2–0.5 m under bias (RCP: 3.8–6.3 m) |
| L2 | variance decomposition at the binding piers | `mechanism_decomp.py` | coherent share 79–89 % under tracking; LQG leaves 1.5–3.8 m coherent spread, risk-optimal designs 0.4–1.8 m |
| L3 | FUS-RCP, FUS-V1, HIST-RCP in simulation, 5 scenes × 100 runs × 2 truths | `info_pilot.py` | of 500 runs (nominal / bias): FUS-RCP 0 / 1, RCP 0 / 74, HIST-RCP 1 / 3, LQG 25 / 94 |
| L4 | CC-LQG in simulation | `info_pilot.py` | 18 / 97 of 500 (LQG 25 / 94, RCP 0 / 74) |
| L5 | model-predicted envelope (GMS D3, Uc/U 0.4–0.95) | `info_value.py`, `envelope_summary.py` | 1 % risk: LQG 0.53 U, RCP 0.75 U (0.55 U with log error), FUS-RCP 0.77 U (0.75 U) |

## C. Additions for the server (prepared; launch is the user's decision)
`bash scripts/run_v2_info.sh smoke`, then `bash scripts/run_v2_info.sh [workers]` (resumable). Completeness:
`python experiments/v2/check_complete.py --set info`. Report: `results/v2/info_summary/info_report.md`
(`experiments/v2/aggregate_info.py`). All synthetic additions share the plan cache of `rcp_bench`, and the
semireal additions that of `rcp_semireal`, so comparisons with V2 are paired run by run.

| id | config | design | cases | est. core-h |
|---|---|---|---|---|
| E1 | `rcp_info_bench.yaml` | FUS-RCP, HIST-RCP, FUS-V1, CC-LQG on the 24 scenes | 384 | ~10 |
| E2a | `rcp_info_robust.yaml` | FUS-RCP, HIST-RCP, CC-LQG under the 11 truths | 396 | ~3 |
| E2b | `rcp_sensor.yaml` | log-error tiers × 8 navigators, + RH-CE under the day-to-day tier (25 runs per current); tiers: calibrated 0.3 %/0.2°, day-to-day 2 %/1°, opposite sign, gyro-level 2 %/3°, IMO scale 3.7 % | 483 | ~6 |
| E2c | `rcp_prior.yaml` | FUS-RCP with prior 0.5 %/0.25° and 4 %/3° (default 2 %/1° in E2b) × 4 truths | 96 | ~1 |
| E3 | `rcp_envelope.yaml` | Uc/U ∈ {0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95} × 9 navigators + RH-CE (25 runs per point) | 259 | ~9 |
| E3b | `rcp_envelope_width.yaml` | W/B ∈ {3, 3.5, 4.5, 5} at Uc = 0.8 U × 7 navigators | 112 | ~1.5 |
| E4 | `rcp_info_semireal.yaml` | FUS-RCP, HIST-RCP, CC-LQG against real survey errors (192 configurations × 10 runs) | 576 | ~10 |
| E5 | `rcp_reserve.yaml` | RCP and FUS-RCP with rudder reserve z_d = 4, tanker downbound (6 scenes) | 48 | ~2 |
| A | step `analytic` | closed form on all 24 scenes and the envelope scenes: decomposition, value of information, bias sensitivity | — | ~4.5 |

Total: 2,354 cases plus the analytic step, about 50 core-h (V2: about 90). Peak memory about 3 GB per worker
for fused designs on the tanker; the analytic step uses at most 8 workers (`W_ANALYTIC`).

## D. Pre-specified analysis plan (fixed before the runs)
Primary endpoint per scene: the **5 % quantile of the minimum hull-pier clearance** (100 paired runs).
Secondary: the failure rate (contact, grounding or unfinished passage), with Clopper-Pearson intervals.
Feasible scenes are those of V2 (a positive-clearance nominal plan from V1 or RCP0); the infeasible scene is
reported, not pooled. Runs are paired by scene and seed across navigators.

1. **Benchmark (C3, C4)**, feasible scenes: exact McNemar per comparison, Holm over the six, plus a scene-level
   sign test of the 5 % quantile:

   | id | comparison | expected |
   |---|---|---|
   | B1 | FUS-RCP vs RCP | no difference |
   | B2 | FUS-RCP vs LQG | FUS-RCP better |
   | B3 | CC-LQG vs LQG | small or no difference |
   | B4 | CC-LQG vs RCP | RCP better |
   | B5 | HIST-RCP vs HFB | HIST-RCP better (compatibility) |
   | B6 | FUS-V1 vs FUS-RCP | FUS-RCP better upbound |

2. **Information quality (C5):**
   - failures and 5 % quantile per truth and navigator;
   - I1: FUS-RCP vs RCP per truth (exact McNemar, paired by current and seed);
   - I3: RH-CE under the day-to-day tier vs its nominal runs (seeds below 25);
   - prior sensitivity: FUS-RCP's failures and 5 % quantile for each prior and truth.
3. **Envelope (C6):**
   - failure rate against Uc/U and W/B per navigator, with intervals;
   - empirical crossing of 1 % and 5 %;
   - comparison with the model-predicted envelope from A.
4. **Reserve (C9):** z_d = 3 vs 4 per navigator. Endpoints: failures, 5 % quantile, mean maximum rudder,
   time above 20°.
5. **Real errors (C8):** configuration-level mean failure per variant; sign tests FUS-RCP vs RCP, CC-LQG vs
   LQG, HIST-RCP vs HFB.
6. **Prediction (C7):** observed vs model-expected failures per navigator; design CPU.

Interpretation rules, fixed in advance:
- A claim is reported as **supported** only if its comparison holds at the pre-specified level.
- Failure counts that rest on a single scene are reported as such.
- Every comparison is reported, whatever its outcome.

## E. Follow-ups after the additions (plan fixed before the runs, 2026-12-17)
Why: the real-error test went against the information designs (F14), and the main benchmark draws its truth from
the planner's own error model. Both are answered on the server by `scripts/run_v2_followup.sh` (README_V2.md).

**Calibration (done, local, deterministic; corrected after the code review).** Is the St. Louis direction error
one rotation of the flow? Method (`experiments/v2/calib_rotation_scale.py`):
- maximum-likelihood fit of global + mid-scale + local parts to the lane-mean cross-flow profiles;
- three lanes 40 m apart, more than the residual's cross-channel correlation, so their local parts are nearly
  independent;
- fits on two survey pairs at a time, because the third pair is the sum of the other two;
- likelihood ratio referred to a parametric bootstrap under a null that puts all non-global structure into a
  short-range field (generous to the null).

| pairs | mid-scale | global | bootstrap p |
|---|---|---|---|
| 2016→2020 + 2020→2024 | 2.41° at 200 m | 0° | 0.045 |
| 2016→2024 + 2020→2024 | 1.83° at 150 m | 0.9° | 0.030 |
| 2016→2020 + 2016→2024 | 1.61° at 200 m | 0° | 0.17 |

- The point estimates agree: a rotation of about 2° varying over 150–200 m, with little global part. The
  evidence against one global rotation is moderate, not overwhelming.
- The first version overlapped the lanes and pooled the dependent third pair. It reported a likelihood ratio
  of 26.7 with a chi-square p of 2e-6. Both were wrong (code review, 2026-12-17).
- The speed error shows no mid-scale term.

The planner's model gains the term `sd_dir_mid_deg` / `ell_dir` (stochlin.CurrentErrorModel; truth sampler
uncertainty.PerturbedCurrent). In M1 and M2 the short-range field is V2's: only the structure of the rotation
along the reach changes, with about the same error budget.

**Local pilot (done; 8 real-error configurations, 240 runs paired with V2):**

| design | failures, V2 model | failures, mid-scale model |
|---|---|---|
| HIST-RCP | 45 | 1 |
| FUS-RCP | 25 | 13 |
| RCP | 11 | 7 |

The configurations were selected for their V2 failures, so the full set decides.

| id | experiment | cases | comparisons (unit) | expected |
|---|---|---|---|---|
| M1 | real errors, 192 configurations, 7 navigators with the mid-scale model | 1,344 x 10 | per navigator mid vs V2 model (configuration sign test); ranking under mid: RCP vs LQG, HFB, CC-LQG, POL; FUS-RCP and HIST-RCP vs RCP | HIST-RCP and FUS-RCP improve; RCP no worse; obs/exp closer to 1 |
| M2 | synthetic GMS D3, truths dir_mid / dir_mid@mid / nominal@mid (2.3° rotation varying over 200 m instead of V2's global 2.3°; field and scale unchanged), 5 navigators | 180 x 25 | per navigator, runs paired by seed (McNemar): dir_mid@mid vs dir_mid (right model), nominal@mid vs nominal (cost if V2 was right) | history designs fail under dir_mid with the V2 model and recover with the mid model; small cost under nominal |
| H0 | shallow-water flows (ANUGA) of a two-bridge reach: 3 scenarios (section-mean current downbound 0.40 / 0.50 U, upbound 0.30 U; about 1.55 times that in the spans) x (forecast + 12 members: discharge N(1, 0.1), inflow skew N(0, 0.25), Manning U(0.025, 0.035), and a changed river bed: random shoals and scour, sd 1.0 m, 150 m along / 60 m across, as between bathymetric surveys) | 39 flows | fitted error structure per ensemble (global / mid-scale / local direction) | descriptive: a mid-scale term is claimed only if its length exceeds 3 x the local cross length; the planner models are calibrated in any case |
| H1 | navigation in the members' flows, plan on the forecast; planner model calibrated on the other members | 432 (x 10; RH-CE x 4) | member-level sign tests: RCP vs V1, LQG, HFB, POL, CC-LQG, RH-CE; FUS-RCP, HIST-RCP vs RCP; X@mid vs X@v2 | RCP's lead holds without a model-drawn truth; obs/exp reported |

Rules as in D:
- a claim is supported only if its comparison holds;
- every comparison is reported, whatever its outcome;
- members (H) and configurations (M1) are the statistical units, because their runs share one flow.

**Amendment (2026-12-17, after a code review and before any follow-up result):**
1. *Completeness* is checked case by case: every expected case id must have a successful record with its
   run count (`check_complete.py --set followup`). The flow fields and their calibration are checked too.
   The report stops (exit 1) if anything is missing, and a failed flow solution stops the pipeline before
   navigation.
2. *Observed / predicted failures* use only runs whose navigator has a model prediction. Navigators that
   could not plan are counted separately, and a ratio without predicted failures is reported as "–".
3. *Units of analysis.*
   - M1: the 192 configurations come from three surveys (a reversed pair negates the error field), so they
     are not independent. A real-error claim is **supported** only if two conditions hold:
     - the configuration-level sign test gives p < 0.05;
     - the effect has the same direction in each of the three survey pairs.

     The configuration-level p value is descriptive.
   - H: every scenario draws its own ensemble members (seed from the ensemble seed and the scenario name), so
     the 36 members are independent. A claim is **supported** if the pooled member-level sign test gives
     p < 0.05 and the effect has the same direction in each scenario. Per-scenario tests (12 members) are
     reported alongside.
   - M2: runs have independent seeds and are paired by current and seed (exact McNemar), as planned.
4. *Upbound flows* get the same inflow development length as downbound ones: the flow domain's upstream
   margin follows the flow direction.
5. *From the independent review (same day, before any follow-up result):*
   - The direction-error fit now uses non-overlapping lanes and stations. The St. Louis test uses independent
     survey pairs and a bootstrap null (see "Calibration" above).
   - The straight-channel ensemble produced almost no direction error (at most 0.3°). That was below the
     planner's floor (0.02 m/s, about 1° at these speeds), so H mainly tested discharge error. The members
     therefore also get a changed river bed, the physical source of survey-to-survey direction errors.
   - The hydro planner models give the along and cross components their own correlation lengths; the cross
     error no longer borrows the along error's 750 m. The report flags a scenario whose fitted direction error
     is below the floor, which would make the @v2 arms uninformative.
   - M1 shares rcp_semireal's plan cache, and the report lists the share of reused plans. Hydro plans are
     shared across members (one V1 plan per scenario). Every hydro case checks its geometry against the
     flow field's.

**Results (server `04105b7`, analysed 2026-12-18; `notes/v2_convergence_assessment.md` section 1).**
The run is complete (1,956 cases) and the report rebuilds identically from the records.
- **M1:**
  - HIST-RCP improves (100 → 58, fewer in all three pairs) but p = 0.078: not supported.
  - FUS-RCP does not improve (47 → 58).
  - RCP has no significant change (22 → 34, p = 0.39).
  - obs/exp is closer to 1 for six of seven designs: supported (descriptive).
  - Only CC-LQG's improvement (107 → 32) passes the strict rule.
  - F12 (V2 model) passes the strict rule.
- **M2:**
  - History designs fail under the between-bridge truth: supported.
  - They recover with the right model: not supported for HIST-RCP (24 → 18, p = 0.26); partly for HFB
    (p = 0.036) and LQG (p = 0.003).
  - "Small cost if V2 was right": not supported. RCP 0 → 7 (p = 0.016), HIST-RCP 1 → 16, LQG 17 → 29.
- **H0:** the gate fails in all three scenarios; no mid-scale claim.
- **H1:** one failure in 4,104 runs; every comparison is a tie; nothing can be supported (F18).
- **Programme closed for submission.** No further runs are planned; see the convergence note, section 4.
