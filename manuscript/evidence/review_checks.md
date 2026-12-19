# Numbers checked or recomputed for the JMSE revision after the independent review (2026-12-18, late night)

All values below were recomputed from archived results in this session (no new simulation). Sources in brackets.

## Measured survey-to-survey errors (results/v2 rcp_semireal + rcp_info_semireal, via experiments/v2/paper_tables.py loaders)
- Configurations without a plan for V1's planner (hence for V1, LQG, HFB, POL, which sail V1's plan): two,
  ('real' = measured speeds, 2020 predicting 2024, upbound, n0 = +90 m, known and uncertain discharge), 10 runs each.
  In these two configurations RCP failed 3 times, CC-LQG 19.
- Excluding them (190 configurations, 1,900 runs per navigator): failures RCP 19, LQG 81, CC-LQG 88, HFB 96, POL 11,
  POL0 100, HIST-RCP 80, FUS-RCP 27, V1 371.
- Configuration-level counts (configurations with fewer failures for RCP : for the navigator), sign test:
  LQG 15:5 (p = 0.041), CC-LQG 14:3 (0.013), HFB 17:3 (0.0026), POL 3:6 (0.51), POL0 16:2 (0.0013),
  HIST-RCP 19:2 (2.2e-4), FUS-RCP 7:5 (0.77). Per survey pair (navigator vs RCP): LQG 49:2, 16:12, 16:5;
  CC-LQG 14:2, 53:12, 21:5; HFB 40:2, 24:12, 32:5; POL0 31:2, 61:12, 8:5 (RCP fewer in every pair for these four).
- Table 4 contact columns (measured-speed variant) exclude the 20 no-plan runs of V1, LQG, HFB and POL;
  "not recorded" = equal clearances recorded at both bridges (paper_tables.py).
- Construction (src/bridgenav/semireal.py, experiments/configs/v2/rcp_semireal.yaml): bridge 2 anchored 40 m inside
  the surveyed section (s = 1940-2440 m); approach 4L, exit 3L; upstream of the section the edge transect's field is
  held constant along the channel (170 m of the 420 m approach for D = 2L, 275 m for D = 3L); linear interpolation
  between transects ~80 m apart; 10 runs per configuration.

## Benchmark (results/v2 rcp_bench + rcp_info_bench; info_summary/A_bench_per_scene_failures.csv)
- Scene-level failure counts (scenes with more : fewer failures than RCP): LQG 5:3 (sign p 0.73), CC-LQG 3:3,
  HFB 3:3, POL0 1:3, POL 5:3, HIST-RCP 1:2, FUS-RCP 1:1. RCP's 5 failures are all tanker runs.
- Runs failed only by the navigator that lie in GMS D = 3L, 0.8U: LQG 16 of 27, CC-LQG 15 of 18, POL0 15 of 15,
  HFB 12 of 37; RH-CE's 6 failures all in that scene. POL: 54 of 61 failures in GMS D = 2L and 3L at -0.3U (upbound);
  HFB: 23 of 37 there.
- CC-LQG vs LQG (pre-specified B3): failures 18 vs 27; discordant 12 (only CC-LQG) : 21 (only LQG); McNemar p 0.16
  (unadjusted); CC-LQG's q05 higher in 17 scenes, lower in 3.
- FUS-V1 (FUS-RCP's feedback on V1's plan) vs RCP: 50 vs 5 failures; McNemar p 2.1e-10; RCP's q05 higher in 13,
  lower in 8 (p 0.38).
- Observed / predicted failures, 23 feasible scenes (rcp_bench_summary.csv, pred_p x n): LQG 1.05, V1 1.17,
  RCP0 1.07, CCP 1.08, POL0 1.18, HFB 1.47, V1-STIFF 1.51, RCP 2.33, POL 16.7; V1-LQI 1.55 against V1's prediction
  (the TV-LQR prediction does not describe the integral tracker).
- Risk level: RCP-z1.0 4 and RCP-z3.0 2 failures in the seven GMS scenes with D <= 3L (all in D = 3L, 0.8U); RCP
  (z = 2) 0 there.
- Infeasible scene GMS D = 2L, 0.8U: RCP 100/100, V1 100, RCP0 99, HFB 98, LQG 97, POL 97, POL0 89, RH-CE 23/25.
- Nominal clearance: SCP (RCP0) above V1's planner in all 24 scenes, mean 0.50 m (macro NomGainMean).
- Design CPU (rcp_bench_summary.csv): RCP GMS median 31.6 s, max 83.4 s; tanker 247.9 s, 387.3 s.
  FUS-RCP (info_report.md F): median 102 s, max 830 s over 34 scenes of both vessels.

## Envelope (results/v2_local/info/envelope_D3.csv vs info_summary/C_envelope.csv, 5 % crossing)
- predicted / simulated: LQG 0.640 / 0.640, HFB 0.690 / 0.713, POL 0.812 / 0.804, RCP 0.857 / 0.828,
  FUS-RCP 0.868 / 0.842, HIST-RCP 0.768 / 0.822. P(RCP higher) >= 0.980 for the four competitors (envelope_ci.md).
- At W = 3.5B, 0.8U: deployed RCP risk-calibrated clearance -0.65 m (info_report.md G); re-solved cone program
  -0.35 m (method_theory_gms.md).

## Closed form (method_theory_gms.md, method_theory_kvlcc2.md, results/v2_local/theory/*.json)
- Exact-purification advantage of the drift history over the measured current (causal bound): GMS 0.10-0.41 m,
  tanker 0.13-0.48 m.
- Crossover of the history's allowance (unit 0.5 m, 0.5 deg; designs use 3 units): GMS in currents x0.38-0.73,
  still water x1.07-1.75; tanker in currents x0.55-1.29, still water x1.35-2.32.
- Items and intervals: GMS 1,376 items, 84-98 intervals; tanker 3,000-3,004 items, 160-187 intervals.
- H2 (LQG) reserve excess, GMS D = 3L: -0.8 deg at 0.4U, +0.6 to +10.5 deg from 0.5U to 0.95U.

## Figure 4 (figdata passages/policy)
- RCP's deviation from its plan at bridge 2 over the 100 runs: mean 0.03 m, sd 3.48 m; run 5: 9.10 m (largest).
  RCP's plan at bridge 2: n = 50.2 m in the opening 33.5-71.5 m. Closed-form sd there 2.87 m.
- Weights for the correction at station 59: 32 stations before -1.5L; RCP -7.3 to +3.6 deg per m/s apart from the
  first (-18.7); H2 -1.6 to +0.4 apart from the first (-3.5).

## St. Louis harbour (rcp_site_summary.csv, rcp_site_swap_summary.csv)
- Navigators run: V1, ILOS, LQG, POL, RCP, RCP0, CCP. No contact in any run. 5 % clearance at the measured bridges
  36.8-70.3 m (swap test 50.9-73.3 m; no failures in the swap test).
- Failures: 2016 upbound CCP 20 groundings; 2024 upbound: V1, LQG, POL no plan (100 each), RCP 12, RCP0 13, CCP 13,
  ILOS 16 unfinished (time limit 6,000 s, src/bridgenav/experiment.py).

## Shallow-water test (followup_report.md H; experiments/configs/v2/rcp_hydro.yaml)
- Planners design with error models fitted leave-one-out to the other members. Predicted failures in down_050:
  V1 21.52, LQG 5.08, HFB 4.84, HIST-RCP 2.70, CC-LQG 0.86; none observed. One failure in 4,104 runs
  (FUS-RCP@v2, down_040). 120 runs per navigator and scenario (RH-CE 48).

## Other checks
- Crab relation (Appendix A): neglected terms at most 0.51 deg for |chi| <= 20 deg, -0.6 <= Uc/U <= 0.95,
  |Vx/U| <= 0.15 (dense grid, computed in this session).
- Pollard & Read (1989) abstract (OpenAlex W1978314156): calibration sd < 0.2 deg and 0.3 %; day-to-day variations
  up to 1 deg and 2 %, the angle from gyro-compass wander.
- IMO MSC.96(72): 2 % or 0.2 kn, whichever is greater; 0.2 kn = 3.7 % of 2.78 m/s.
- ANUGA cited as software (package metadata of anuga 4.2.0: https://github.com/anuga-community/anuga_core).
- Tracker uses the log's water-relative velocities (src/bridgenav/closedloop.py), so log errors affect V1.

# Audit for the scientific revision (2026-12-19; code and raw records only, no new simulation)

## What the implementation does (src/bridgenav, experiments/v2/run_rcp_bench.py, experiments/configs/v2/*.yaml)
- HIST-RCP and FUS-RCP: `derive_info` designs the feedback (infoset.design, per-station rows) on RCP's converged plan,
  frozen; the plan is not redesigned for these feedbacks. FUS-V1: the same on V1's plan.
- RCP and POL0 use `block: 2` in every synthetic config (rcp_bench, envelope, robust, sensor, semireal, info_*, hydro)
  and `block: 3` at St. Louis (rcp_site, rcp_site_swap): gains constant over b intervals, acting on b-station means
  (RiskCalibratedPlanner.blocks, station_policy = H Lam P). LQG (optimize_policy_h2), POL (optimize_policy), HFB
  (optimize_policy_meas) and FUS-RCP/HIST-RCP/FUS-V1 (infoset.design) use per-station gains with lag 1. With b = 1
  the averaging matrix P is the identity; station means are the field at the nominal station plus noise
  eta = 0.07/sqrt(8) in every design.
- method_theory.py re-solves the cone program on RCP's plan with per-station current rows (ins.current_rows) and
  zero log prior; the deployed RCP policy is the block-2 SCP policy (0.4 m GMS / 0.6 m tanker below, Table A4).
- Fallbacks (controller_factory): HFB with no policy -> PlanTracker alone; info designs with no policy -> base
  plan's tracker; POL/LQG with no policy -> zero feedback; navigator without a plan -> status "no plan" (fails all).
- HFB's policy SOCP was infeasible in GMS D = 3L, -0.3U in rcp_bench (4 seed chunks), rcp_robust (44 cases = every
  truth at -0.3U), rcp_sensor (20 cases = every log tier at -0.3U) and rcp_mid_synth (12 cases): HFB = V1 there
  (identical failures and q05). POL's design failed (Clarabel) in 2 configurations of rcp_semireal_mid.
- Speed log: simulate() applies log scale/misalignment and noise to the measured (u, v) of every navigator; the
  TV-LQR tracker feeds back v - v_ref; the history rows (HIST_IDX = n, psi, v, r) include the log's sway velocity;
  FUS-RCP and HIST-RCP model (b, eps) with LOG_PRIOR (2 %, 1 deg); HFB does not.
- ANUGA test: planner models are leave-one-member-out fits (hydro_fields.calibrate, `loo`), two forms ("mid",
  "v2"); ensemble perturbation sizes are assumptions; the bed perturbation was added after a pilot with
  direction errors <= 0.3 deg (manuscript/experiments.md section E, amendment 5).
- Pre-specification history (notes/v2_research_log.md 2026-12-17 "CRITICAL REVIEW before the full runs";
  manuscript/experiments.md sections D and E; v2_literature_reassessment.md 6.1): V2 plan = McNemar + Holm over
  comparisons with RCP, configuration-level tests under measured errors; q05 adopted as primary endpoint after the
  V2 results and pre-specified for the additions (B1-B6, Holm over six); the "same direction in each survey pair"
  rule fixed before the follow-ups (amendment 3) and applied retrospectively to F12.

## Recomputed from raw records (results/v2/rcp_*/results.jsonl)
- Benchmark, RCP vs HFB: 37:5 discordant (all scenes), 23:5 without GMS D3 -0.3U (p 9.1e-4 unadjusted); q05 RCP
  higher 18 / lower 4, without that scene 17 / 4 (sign p 0.0072).
- POL vs LQG: downbound (Uc > 0) discordant 3:22 (p 1.6e-4), upbound 54:1, still water 0:0.
- RCP vs LQG: tanker 5:1 (p 0.22; RCP tanker 5, LQG tanker 1), GMS 0:26; excluding GMS D3 0.8U 5:11 (p 0.21).
  POL0 vs RCP excluding that scene 0:4.
- Median q05 gain of RCP over all 23 scenes: LQG 1.66 m, CC-LQG 1.12 m, HFB 0.60 m. RCP lower than LQG in
  KVLCC2 D2 0.0 and 0.4; than CC-LQG in KVLCC2 D2 0.8, 0.0, 0.4; than HFB in KVLCC2 D2 0.0, D2 0.4, D3 0.0, D4 -0.3.
- Measured errors, all 192 configurations (protocol): RCP 22, LQG 101 (17:5, p 0.017), CC-LQG 107 (16:3, 0.0044),
  HFB 116 (19:3, 8.6e-4), POL 31 (5:6, 1), POL0 106 (17:2, 7.3e-4), HIST-RCP 100 (21:2, 6.6e-5), FUS-RCP 47 (9:5,
  0.42), V1 391; per pair (2016/2020, 2016/2024, 2020/2024) RCP 2/12/8. In the two no-plan configurations
  HIST-RCP and FUS-RCP failed 20 of 20, CC-LQG 19, POL0 6, RCP 3.
- Pre-specified measured-error comparisons of the second run: FUS-RCP vs RCP 47 vs 22 (fewer:more 5:9, p 0.42);
  CC-LQG vs LQG 107 vs 101 (13:8, p 0.38); HIST-RCP vs HFB 100 vs 116 (9:9, p 1).
- Robustness and log tiers, HFB at +0.4U and +0.8U only (its feedback active): nominal 12, scale 20 % 16, rotation
  5 deg 17, field x2 61, ell x2 24, band 43, sensor x4 12, rudder -20 % 31; log calibrated 9, IMO 12,
  day-to-day -2 %/-1 deg 34, +2 %/+1 deg 18, 2 %/3 deg 72.
- Envelope (5 %): POL 0.80U [0.74, 0.82], POL0 0.73U [0.71, 0.75], P(RCP higher) 0.973 and 0.980; closed-form
  5 % crossings LQG 0.640, HFB 0.690, POL 0.812, RCP 0.857, FUS-RCP 0.868, HIST-RCP 0.768.

## Card & Hermanson (1987), Proceedings of the Marine Safety Council 44(7):158-164 (read from the OCR text layer
## of the USCG archive PDF in the browser pane)
- Four bridges within 1.2 mi (MLK 180.2, Eads 180.0, Poplar Street 179.2, MacArthur 179.0); course change of about
  10 deg between Eads and Poplar Street; Nov 1971 - May 1985: 33 tow collisions in the harbour, 28 at the four bridges.
- 21 of 28 at high water (St. Louis gauge >= 20 ft); 24 of 28 downbound; set from the Missouri toward the Illinois
  shore above MLK, continuing between Eads and Poplar Street, stronger above 20 ft.
- Causes (their Table 3): 22 operator error, 6 material failure; 14 "misjudged current" (one with wind) and 1 "did not
  determine current set" (15 of 28); 3 "failed to align tow".
- Typical accident: tow not aligned for the Poplar Street bridge, attempted to stop, struck its Illinois pier.
- 8-12 mph through the bridges: 4-6 min for course correction after reaching MLK, the remaining bridges being inside
  the stopping distance; common tow length 1,200 ft (0.2 mi = 0.9, 0.8 mi = 3.5 tow lengths).
- USCG 2019 temporary safety zone (84 FR 20544, docket USCG-2019-0334): cites increased flow rates and river height
  making navigation extremely difficult due to the number of highway and railroad bridges.

## Kinematic numbers in the Introduction (computed from Eq. crab, L 105 m, B 9.5 m, U 2.777 m/s, D 3L, shift 0.5L)
- Mean course 9.46 deg; time between bridges 113 s (still), 81 s (0.4U), 63 s (0.8U); hull skew (Uc/U) chi 3.78 and
  7.57 deg; swept width (B cos b + L sin b)/cos chi 9.6, 16.6, 23.6 m; drift from a 2.3 deg rotation over a 6L
  approach 7.2 m (0.4U), 11.2 m (0.8U).

## Added after the independent review (2026-12-19)
- Rudder saturation (max_rudder >= 34.9 deg) in the benchmark, runs of 23 feasible scenes: RCP GMS 32/1100, tanker
  155/1200 (5 of these failed); LQG 6/1100, 51/1200; V1 9/1100, 2/1200; POL0 37, 142; FUS-RCP 38, 167; HIST-RCP 5, 107.
- Benchmark failures by direction (A_bench_per_scene_failures.csv): downbound POL 6, RCP 5, POL0 16, LQG 25; upbound
  V1 46, LQG 2, HFB 23, POL 55, FUS-V1 43, FUS-RCP 1, RCP/CC-LQG/HIST-RCP/POL0 0; still water: no failures.
- Mean peak rudder of the tracked plans (info_report A): V1 22.4 deg, RCP0 (SCP nominal plan) 27.4 deg.
- Deployed RCP risk-calibrated clearance (info_report G, D = 3L, W = 4B): GMS 0: 11.76, -0.3: 11.80, +0.4: 8.28,
  +0.8: 1.68, +0.95: -1.06; KVLCC2 +0.4: 41.50, +0.8: 26.30 (re-solved m*(z_d) 11.78, 11.99, 8.44, 1.98, -0.71, 41.65,
  26.79). The re-solve (infoset.design -> optimize_policy_meas) uses reg = 1e-4.
- Hydro (followup_report H): "RCP" = varying-rotation ("mid") design, "RCP@v2" = uniform; upbound q05 RCP 5.84,
  RCP@v2 8.61, others 7.43 (HIST-RCP) to 10.62 (HFB); pooled RCP 5.16, RCP@v2 5.29; fitted models have dir_global 0.
- Pre-specified scene-level sign tests (second campaign): B1 17:5 p 0.017; B2 20:2 p 1.2e-4; B3 17:3 p 0.0026;
  B4 3:19 p 8.6e-4; B5 19:3 p 8.6e-4; B6 5:18 p 0.011.
- Samples per 15-m station at 2 Hz: GMS 0.8U about 6, tanker 0.8U about 4, GMS -0.3U about 15 (design assumes 8).
- GMS model check (tests/test_core.py::test_gms_matches_pymaneuvering): accelerations vs pymaneuvering, rtol 1e-9;
  research log: relative error < 3e-12.

## Second reviewer round (2026-12-19, evening)
- Plan rudder (experiments/v2/plan_rudder.py on the local plan cache results/v2_local/info, same keys as the server):
  share of control intervals at the 20-deg planning limit, SCP max-min plan (RCP0) vs RCP's joint plan, downbound
  scenes: GMS 0.4U D2/D3/D4 0.43/0.49/0.52 vs 0.27/0.20/0.21; GMS 0.8U D3/D4 0.31/0.37 vs 0.13/0.14; tanker 0.4U
  0.44/0.35/0.35 vs 0.30/0.12/0.14; tanker 0.8U 0.26/0.23/0.23 vs 0.11/0.11/0.13 (range 23-52 % vs 11-30 %). Mean
  nominal rudder (deg): RCP0 10.4-12.7, RCP 7.4-10.6; per-scene difference 1.6-4.8 deg. V1 plans (GMS, where cached):
  6-9 % at the limit, mean 4.7-6.9 deg.
- Nominal clearance (rcp_bench_summary.csv plan_margin), RCP0 minus RCP: downbound GMS 0.84-2.80 m, tanker 1.81-5.68 m;
  still water and upbound 0.09-1.06 m; median over 23 scenes 0.92 m.
- Simulated mean peak rudder / share of time above 20 deg (info_report A): V1 22.4/0.07, LQG 23.2/0.08, POL 26.4/0.11,
  POL0 30.1/0.24, RCP0 27.4/0.23, RCP 29.6/0.18, CC-LQG 28.1/0.21, HIST-RCP 27.9/0.17, FUS-RCP 29.3/0.18.
- Rudder reserve: per interval P(saturation) <= Phi(-z_d) on the side of the planned rudder (0.135 % for z_d = 3) and
  <= 2 Phi(-z_d) in total; method_theory's "no reserve" design uses z_d = 1e-3, i.e. m*(0) (the manuscript's earlier
  m*(inf) was wrong notation).
- Figure 7 / Figure 4 audit: see figure_data.md (deployed vs re-solved policy; true vs measured current error).

## Whole-manuscript rewrite (2026-12-19, night)
- Envelope of the variants (envelope_ci.md, 5 % level): FUS-RCP 0.842U [0.818, 0.859], P(RCP higher) 0.216;
  HIST-RCP 0.822U [0.676, 0.846], P(RCP higher) 0.698. Closed-form envelope predictions exist only for FUS-RCP,
  HFB, HIST-RCP, LQG, POL, RCP and the tracked plan (envelope_D3.csv), not for CC-LQG, POL0 or RH-CE.
- Deployed vs re-solved RCP (Table A4): GMS 0.02, 0.19, 0.16, 0.30, 0.35 m; tanker 0.15, 0.49 m.
- POL vs RCP downbound: 6 vs 5 failures (A_bench_per_scene_failures.csv); POL vs LQG upbound discordant 54:1.
- History crossover: multipliers of the base floor SD (0.5 m, 0.5 deg): GMS in currents x0.4-0.7 -> 0.2-0.35 m and
  deg; tanker -> 0.3-0.65 m and deg (method_theory_*.md; run_rcp_bench.HFB_FLOOR_SD).

## Second whole rewrite (2026-12-19, late night): running-example table (Table 6, tab:runex)
Sources: results/v2/rcp_summary/rcp_bench_summary.csv (server; scene gms, D_L 3.0, Uc_U 0.8) and
experiments/v2/plan_rudder.py on results/v2_local/info (the local plan cache reproduces the server plans: RCP0
margin 6.5544 m, RCP 3.7458 m in both).
| | V1 (tracked) | RCP0 = POL0's plan | RCP |
| plan_margin [m] | 6.042684 | 6.554434 (POL0 row 6.554165) | 3.745778 |
| intervals at >= 19.5 deg | 0.09 | 0.31 | 0.13 |
| mean planned |rudder| [deg] | 6.33 | 11.11 | 7.44 |
| failures, tracking only | 48 (V1) | 48 (RCP0) | - |
| failures with risk-optimal current feedback | 4 (POL) | 15 (POL0) | 0 (RCP) |
| clr_q05 [m] | 0.23935 (POL) | 0.0 (POL0) | 1.11805 (RCP) |
| pred_p | 0.03525 (POL) | 0.128 (POL0) | 0.0195 (RCP) |
Also: RCP design info in this scene: risk_margin 1.68 m, max_rudder_sd_deg 11.68 (= (35 - 0)/3 limit);
LQG 16 failures; V1-LQI 12; V1-STIFF 27; RCP-z1 4, RCP-z3 2.
Fig. 7d (policy.npz, closed form): sd_rcp < sd_lqg from -3.5L to 3.25L (at the bridges 2.14/3.02 vs 3.34/3.38 m);
crosses at about 3.3L; beyond: 3.67 vs 3.43 at 3.5L, 5.10 vs 3.43 at 4L (shown), 10.96 vs 4.88 at 7L (not shown).
Survey-speed contact locations (Table 7): bridge 2 > bridge 1 for every design except FUS-RCP (19:19).

## Refinement round after the review of fbadb4a (2026-12-20)
Running example, plan geometry and rudder by segment (cached plans, identical to the server's; s from the passage
start, B1 at 630 m, B2 at 945 m, L = 105 m; segments: approach s < B1 - L, near B1 |s - B1| <= L, between, near B2):
| plan | approach mean |rudder| / at 20 deg | near B1 | between B1 and B2 | near B2 | heading at B1 / B2 | n at B1 |
| tracked (V1) | 5.2 deg / 0.00 | 6.6 / 0.00 | 19.6 / 0.67 | 10.5 / 0.27 | 12.3 / 16.6 deg | 1.89 m |
| SCP max-min (RCP0) | 12.8 / 0.14 | 15.8 / 0.53 | 20.0 / 1.00 | 13.5 / 0.60 | 11.2 / 16.3 deg | 2.21 m |
| RCP | 6.9 / 0.06 | 7.7 / 0.13 | 19.7 / 0.67 | 12.0 / 0.27 | 12.0 / 13.1 deg | 4.28 m |
(n increases toward the second opening; RCP passes B1 2.4 m further toward it.)
Closed-form spread (rcp_bench_summary.csv: plan_margin minus pred_q05): POL0 6.554 - (-1.394) = 7.9 m;
POL (tracked plan) 6.043 - 0.297 = 5.7 m; RCP 3.746 - 1.154 = 2.6 m.

## Review of 7abcd61 (2026-12-20): verification and new analyses (scripts: experiments/v2/reserve_check.py,
## experiments/v2/review_analyses.py; both read-only, no simulation)
- Geometry: for an aligned hull the clear intervals of the two openings overlap by S = W - B - Delta = 3B - 0.5L:
  GMS -24.0 m (forced shift >= 24 m), KVLCC2 +8.9 m (straight path possible, clearance <= ~4.5 m).
- RCP vs POL0 (rcp_bench_summary.csv), 11 feasible downbound scenes, tail clearance difference (0.05 m threshold):
  2L 0:1:2, median -0.11 m (GMS 0.4U -0.11; tanker 0.4U +0.01, 0.8U -0.40); 3L 4:0:0, median +1.99 m
  (0.43, 1.12, 2.87, 9.03); 4L 4:0:0, median +0.83 m (0.10, 0.80, 0.85, 2.46). Predicted gains at 2L 0.79, 0.87, 3.72.
- Per-run records (results/v2/rcp_bench/results.jsonl; fields k, clr, contact, grounding, bank, max_rudder,
  frac_gt20, time, finished, failure, clr_bridge[B1, B2]): RCP passages with peak rudder >= 34.9 deg: GMS 4-6 %,
  tanker 2L 23 % / 18 %, 3L 16 % / 16 %, 4L 15 % / 8 %. Share of passages whose minimum clearance is at bridge 2,
  downbound medians: V1 0.55, LQG 0.56, POL 0.57, POL0 0.57, RCP 0.19 (range 0.11-0.59); running example V1 0.40,
  LQG 0.58, HFB 0.50, POL 0.58, POL0 0.59, RCP 0.19.
- Objective -> prediction -> simulation (RCP, 23 scenes): m2 (plan cache risk_margin) minus predicted q05
  0.27-1.00 m; predicted minus simulated q05: GMS median 0.32 (max 1.05), tanker median 1.68 (max 5.85 at 2L 0.4U,
  5.06 at 2L 0.8U). Running example 1.68 -> 1.15 -> 1.12 m.
- Rudder reserve of accepted RCP policies (34 in results/v2_local/info: 12+12 benchmark, 6 envelope currents,
  4 widths): reconstruction reproduces stored risk_margin and max rudder sd to 0.01; cached plans match server
  plan_margin within 1e-3 m in 22 of 24 scenes, 0.016 and 0.058 m in kvlcc2 D3/D4 -0.3U. GMS: worst excess 0.21 deg,
  8 of 2,002 intervals > 0.1 deg, none > 1 deg, min effective level 2.96. KVLCC2: worst 3.20 deg (D3 0.8U), 1.43 /
  1.49 deg (D2 0.4U / 0.8U), 52 of 2,080 intervals > 0.1 deg, 8 > 1 deg, min effective level 2.54 (Phi(-2.54) =
  0.55 %). Cause: RiskCalibratedPlanner.merit penalises reserve violations only with fixed_policy (CC-LQG); the
  accepted (re-simulated, re-linearised) plan is not re-checked. Not fixed in code (would require new server runs);
  disclosed in Sections 4.3 and 7.2 and Appendix F.5.
- Section 2 citations checked against refs.bib titles: lee2019current and to2021current are estimation papers (not
  MPC); zhang2020obca is general optimisation-based collision avoidance; liu2019twobridges computes the effective
  navigable width of two adjacent bridges; rose2025revise is robust motion planning. Text corrected.
