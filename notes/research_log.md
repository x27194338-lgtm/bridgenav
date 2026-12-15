# Research log — autonomous navigation through bridge waterways

All entries in chronological order. Dates are absolute.

## 2026-12-15 — Session 1: orientation

### Prior work of the researcher (MA-Set paper, not to be published)
- Decentralised multi-ASV passage through a bank-bounded contraction; AC-IQN (distributional RL)
  actor with a "manoeuvre-aligned joint-clearance" profile: 9 reference propulsion programmes x 3
  future intervals, vessel/bank margins predicted by frozen networks and combined by a minimum.
- Twin-hull 3-DOF Fossen-type model (L = 5 m), circular collision envelope, self-designed geometry.
- Key internal evidence: computing the clearance profile with the nominal model (no learning) gave
  98.01% joint completion vs 97.77% for the learned profile, i.e. the value lay in the
  model-based response comparison, not in learning. This supports moving to training-free,
  model-based planning.
- Limitations acknowledged in that paper: circular envelope, self-designed waterway, no real data,
  no hydrodynamic interaction, nominal model = simulator.

### Compute and software
- i5-9400F (6 cores), 16 GB RAM, GTX 1660 (6 GB). Windows 11. Python 3.12 venv at `.venv`.
- CasADi/IPOPT cannot load plugins from the non-ASCII user path; an ASCII junction
  `C:\jmse -> C:\Users\<user>\Desktop\jmse` is used to run Python (`C:/jmse/.venv/Scripts/python.exe`).

### E00 — MMG implementation verified (experiments/e00_validate_mmg.py)
- `src/bridgenav/mmg.py`: MMG standard model (Yasukawa & Yoshimura 2015), KVLCC2 coefficients
  (Table 3 of the paper, checked line by line against the PDF), Froude scaling, steering gear with
  rate limit, propeller lag, currents with the along-path current-change inertial term.
- Settings per the paper: U0 = 15.5 kn full scale, rudder rate 1.76 deg/s full scale, fixed rps at
  self-propulsion, R0' from 3-D extrapolation (form factor from the L3 captive data).
- Results vs the paper's own simulations ("Cal." columns):

| Index | L7 ours | L7 paper | Full ours | Full paper |
|---|---|---|---|---|
| A_D' (+35) | 3.30 | 3.31 | 3.59 | 3.62 |
| D_T' (+35) | 3.29 | 3.36 | 3.58 | 3.71 |
| A_D' (-35) | 3.32 | 3.26 | 3.65 | 3.56 |
| D_T' (-35) | 3.29 | 3.26 | 3.64 | 3.59 |
| 1st OSA 10/10 | 5.6 | 5.2 | 6.2 | 5.8 |
| 2nd OSA 10/10 | 16.2 | 15.8 | 20.8 | 20.5 |
| 1st OSA 20/20 | 12.3 | 10.9 | 13.1 | 11.8 |
| 1st OSA -10/-10 | 8.2 | 7.6 | 9.2 | 8.8 |
| 2nd OSA -10/-10 | 10.5 | 10.2 | 12.6 | 12.6 |
| 1st OSA -20/-20 | 16.1 | 14.5 | 18.0 | 16.1 |

- Turning indices within ~4%; overshoots within 0.6 deg (10/10) and 1.9 deg (20/20). The
  port/starboard asymmetry of the turning indices is weaker than in the paper. Residual
  differences are plausibly from unpublished details (resistance extrapolation, servo model).
  TODO: cross-check against an independent open-source implementation.
- Pitfall noted: n_P = 17.95 rps in the paper is the L3 captive-test propeller load, not the L7
  self-propulsion point (10.7 rps here).

### E01 — minimum advance for a settled lateral shift (exploratory, experiments/e01_lateral_shift_ocp.py)
- KVLCC2 form, L = 200 m, 4 m/s, deep water, rudder 35 deg / 2.32 deg/s; end aligned and steady.
- Advance/L for Delta/L = 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5: 2.99, 3.53, 4.19, 4.64, 5.27,
  5.82, 6.22, 6.76. Even tiny shifts need ~3 L: rudder-rate and yaw-inertia dominated.

### Literature/standards surveys completed (notes/lit_A..C) and problem decision (notes/problem_selection.md)

### E02 — inland vessel model (GMS, Yang & el Moctar 2024) verified (experiments/e02_verify_gms.py)
- Own CasADi/NumPy implementation matches pymaneuvering (MIT) to <3e-12 relative error.
- Sign convention: native positive rudder gives r < 0 in NED; mapped delta_native = -delta.
- 35-deg turning, D_T/L: 2.20 (h/T = 8), 2.19 (3), 4.09 (1.5), 6.99 (1.2); overshoots fall in
  shallow water. Rudder rate 5 deg/s assumed (not given in pymaneuvering; to verify with paper,
  whose publisher page is CAPTCHA-protected).

### Planner v1 (src/bridgenav/planner.py) and closed loop (src/bridgenav/closedloop.py)
- Spatial-domain multiple shooting (arc length s), RK4, CasADi/IPOPT; swept separation constraints
  via separating lines shared by both ends of each interval (continuous-time pier clearance up to
  a negligible rotation bulge); two stages (max margin, then min effort with m >= m* - 0.5 m);
  rudder reserve: plan |delta| <= 20 deg (RVW acceptance criterion), 35 deg physical.
- X05 consistency: replaying the planner's delta(t) in the time-domain simulator under a
  non-uniform oblique current: max position error 0.06 m (GMS, 769 s) / 0.02 m (KVLCC2).
- Pitfall found (X04): separator initialisation determines the homotopy class. Nearest-point init
  on an overlapping guess can put a pier on the wrong side -> infeasible local optimum (-12 m vs
  +27 m achievable). Fix: nearest-point direction where the guess is separated, homotopy side
  (pier left/right of the chosen opening) where it overlaps; plus multi-start (simulated ILOS
  guess, crab-free geometric guess, crab guess) keeping the best stage-1 margin.

## 2026-12-15 — Session 1 (continued): engine hardening, real case, server packaging
User instruction: local machine = development / small validation only; full experiments run on
the user's server -> everything packaged as resumable, parallel scripts (README_EXPERIMENTS.md).

### E04 (first closed-loop evidence, synthetic, GMS, 1.5 m/s downbound, 15 deg oblique flow at the
bridges, openings 70 m, offset 60 m, spacing 400 m)
| Method | closed-loop min clearance | contact |
|---|---|---|
| centreline + ILOS | 0 m | yes |
| our path followed by ILOS only | 0 m | yes |
| current-blind kinodynamic plan + TV-LQR | 6.2 m (planned 29.5 m) | no |
| ours (current-aware) + TV-LQR | 26.5 m (planned 26.5 m) | no |
- The current-aware plan used only 1.5 deg of rudder: it lets the oblique current carry the ship
  laterally towards the offset opening (current as a resource).
- NOTE: the ILOS autopilot in E04 was later found mis-tuned (see below); E04's ILOS row is void.

### Engine fixes (all found by small local tests)
1. Memory: IPOPT solver re-created at every multi-start re-expanded the NLP (5.7 GB) -> solver
   built once and reused.
2. Conditioning: separators parametrised about the PIER CENTROID (offset relative to q_j) instead
   of the global origin (lever arm ~1.5 km coupled rotation and offset). A start that failed after
   441 s now converges in ~7 s; ds = 15 m gives margins within 0.05 m of ds = 10 m at 1/6 the time.
3. Time state scaled (tau = t/100).
4. Homotopy: (a) bridges are CLOSED outside the designated span (closure rectangles to the banks;
   real case: IENC "Not to be used for navigation" spans) — otherwise a start found a "bypass"
   around the bridge with a physically impossible margin; (b) track-then-optimise initialisation
   (dynamically feasible trajectory close to the geometric guess before max-min); (c) separator
   angles bounded to +-75 deg around their initial orientation. All starts now converge to the
   same optimum (e.g., 15.71 m in 2-8 s each).
5. Path and current data are evaluated NUMERICALLY at the fixed arc lengths of nodes/RK4 stages and
   passed as constants (no interpolants inside the NLP): memory 0.6 GB (synthetic), 1.6 GB (St.
   Louis 4 bridges, 506 separator pairs), ~80-110 s per full multi-start.
6. Measured current representation for planning: Gaussian basis across the channel x
   piecewise-linear along the channel (path coordinates); exact consistency symbolic vs numeric
   (test), RMS vector error vs the 1,639 ADCP samples 0.156 m/s (mean speed 1.78 m/s reproduced).

### Baseline fairness fix
- ILOS + Nomoto-PID autopilot had closed-loop heading bandwidth 1/T (T = 57.5 s GMS) -> 225 m
  cross-track error even in still water. Re-tuned on still-water tracking only (no current
  knowledge): wn = 5/T, zeta = 0.8, Delta = 2L, sigma = 0.4. St. Louis sailing line: max 7 m
  (still), 12.5 m (measured current); synthetic S-path: 14 m (GMS), 37 m (KVLCC2).
- With the fair baseline, tight synthetic case (D = 3L, offset 0.5L, opening 5B, 1.5 m/s down,
  15 deg oblique): centreline+ILOS nominal contact, MC 0.4-8 m with rudder ~33 deg; ours 8.5-15 m
  with ~14 deg; current-blind plan 1.7 m nominal (planned 17.4 m).

### St. Louis real case (IENC U37UM155 + USGS ADCP May 2024)
- Certified margins (GMS): 74.3 m downbound, 74.0 m upbound; executable plans verified (73.8 m).
  Limited by the 158 m Eads span (half free width minus beam ~74 m): for a 105 m inland ship the
  real spans are wide; the real case tests measured currents/geometry and closed-loop robustness,
  while the synthetic sweeps probe the tight regime.
- The tuned sailing-line autopilot is adequate here (62.5 m clearance).

### Packaging (server)
- runners: experiments/run_margins.py, run_closedloop.py, run_stlouis.py (+ configs), resumable,
  parallel, sharded; aggregate.py (maps, Wilson CIs, paired bootstrap, scenario-approach epsilon).
- scripts/setup_env.sh, scripts/download_data.py (SHA-256 manifest), scripts/run_all.sh.
- tests/test_core.py: 6 tests pass locally in 16 s.

### Receding-horizon baseline fixed (src/bridgenav/rh.py)
- Windows are warm-started from the shifted previous plan (+ geometric starts).
- Bug found: the window's geometric guess ignored openings beyond the window end although the bow
  reaches half a ship length further -> wrong pier sides (homotopy) -> spurious negative margins.
  Fix (also in the planner's guess and the sequential baseline): openings within bow reach define
  the guess and the pier sides.
- Smoke case (GMS, D = 3L, offset 0.5L, opening 5B, 1.5 m/s down, 15 deg): nominal clearance
  full planner 15.3 m > RH-4L 14.8 m > RH-2L 9.5 m > centreline+ILOS (contact). MC (1 run):
  RH-4L 11.2 m, RH-2L 4.5 m.
- Sequential (myopic) open-loop margin 15.58 m vs joint 15.71 m in this generous case; coupling
  gain expected to grow with tighter spacing/offset (server sweep).

### St. Louis end-to-end (1 MC run): sailing-line ILOS nominal 62.5 m / perturbed 56.4 m with 27 deg
rudder; ours 73.9 m / 65.1 m with 18 deg.

### State at end of session 1
- Local verification complete (6 tests pass; smoke runs of all three runners and the aggregator).
- Server-ready package: README_EXPERIMENTS.md, scripts/setup_env.sh, scripts/run_all.sh.
- Pending: full runs on the server; verification of the GMS model against the tables of Yang &
  el Moctar (2024) (publisher page CAPTCHA-protected; implementation already matches the
  open-source reference pymaneuvering to machine precision); optional Vicksburg case.

## 2026-12-15 (session 2) — independent review of certificate and baselines
Request: review whether the benchmark/baselines establish the contribution (esp. vs strong
current-aware RH planners) and whether the feasibility certificate is mathematically valid;
distinguish verified feasibility, solver failure and proven infeasibility. St. Louis only
(Vicksburg kept for later). Full write-up: notes/certificate_and_baselines_review.md.

Findings (previous version):
- `verify()` only re-measured the NLP's interpolated states (no dynamics, no banks, no bound
  between samples) -> not a certificate.
- Pentagonal footprint with a triangular bow is not conservative for full bows.
- Negative NLP margins / IPOPT failures were plotted as margins (read as infeasible).
- No upper bound -> no proof of infeasibility possible; optimality of the local NLP unknown.
- "Scenario-approach" epsilon misnamed (fixed plan + fresh samples = binomial / Clopper-Pearson).
- OURS (plan once) vs RH-kL (replanning) confounded horizon and feedback; horizons 2-4 L only.

Changes:
- certify.py: replay of the planned rudder schedule in the exact model (DOP853, 1e-9), exact
  signed distances (sdist.py, validated vs shapely), continuous-time Lipschitz bound with local
  refinement, banks/land, rudder/rate limits, integration-error estimate. Smoke case: NLP 15.64 m,
  certified lower bound 15.57 m, plan drift 2 mm.
- Footprint: L x B rectangle everywhere.
- bounds.py: Assumption A (envelope of speed/drift/yaw rate at a reference point near the pivot
  point, x_p ~ 0.37-0.4 L for the GMS; battery of extreme manoeuvres in still water AND in the
  scenario's current field — the still-water envelope was violated by 0.25 % in speed by a blind
  trajectory crossing the current gradient, caught by the per-trajectory check) + conservative DP
  over (s, n, psi) -> m_hi >= m*. Smoke case m_hi = 19.37 m (bracket [15.57, 19.37]).
  D = 1.5 L, offset 1 L, 4 B: still water certified 4.2 m (diagonal crossing at 36 deg); with
  2 m/s oblique current all starts give -7.7 m but m_hi = +7.9 m -> undetermined (relaxation
  drops yaw inertia). Bound CPU ~25-30 s per GMS case.
- Outcome classes CERTIFIED / PROVEN_INFEASIBLE / NO_CERTIFICATE / SOLVER_FAILURE; maps grey for
  undetermined; consistency flags (bound/envelope violations).
- RH: OURS-RH (full horizon, identical machinery), BLIND-RH, RH-8L added; 30 deg intermediate
  terminal set, 15 deg at passage end; replanning log + per-run summary (fallbacks, first negative
  predicted margin -> warning distance).
- Aggregation: Clopper-Pearson, horizon table, paired differences vs OURS and OURS-RH.

Smoke closed loop (same case, nominal clearance): OURS 15.2, OURS-RH 15.1, RH-8L 15.1, RH-4L 14.8,
RH-2L 10.1, BLIND-RH 7.4, BLIND 2.0, CL-ILOS contact. -> at D = 3 L a look-ahead >= 4 L matches the
full horizon; current knowledge matters even with replanning.

### Session 2, later: real-case checks
- St. Louis outer bound: first returned -inf (would have declared the certified passage infeasible);
  caught by the bound-violation check. Causes: invalid path coordinates / non-finite enclosures and a
  global Lipschitz inflation of the current box that diverged in the measured shear. Fixes: invalid
  cells get the whole domain as successor; current box = min/max of the field sampled on a 5 m x 2 m
  grid over the reachable region (+ gradient x half grid diagonal); reach cap. Result: valid but
  uninformative there (m_hi = inf; spans wide, certified m_lo = 74.2 m above the 30 m cutoff;
  ~30-38 % of cells given up). Synthetic bounds unchanged/tighter (19.37 m; 6.29 m).
- Envelope battery in the current now stops when a manoeuvre leaves the river (between the banks).
- Plan-to-replay drift at St. Louis: 11 m -> 5 m after replacing the finite-difference current
  Jacobian of the projected field by the analytic one (same formula as the planner); still water
  4 mm, uniform current 6 cm; remaining drift is open-loop amplification in the shear flow
  (heading error doubles every ~350 m). Certificates unaffected (computed on the replay).
- Tests: 10 (new: analytic Jacobian vs finite differences on an angled straight path).

## 2026-12-15 (session 3) — finalisation of the experiment package
- Bug found by checking every config dimension: the 2020 USGS release unpacks without the inner
  survey folder, so `build_stlouis(survey="2020")` would have failed for half of the St. Louis
  cases. Fixed (recursive search for the DA-velocity CSV). Only the 2024 survey had been exercised.
- Runner: `--cover` (subset in which every value of every grid key occurs once), `--set key=value`
  overrides, longest-expected-first scheduling, failed cases retried on re-run, provenance (git
  commit, package versions) in run_info.json. Aggregation de-duplicates retried cases.
- Data: the three input files actually used (IENC U37UM155 edition 102 update 1; USGS 2024 and
  2020 DA-velocity CSVs, 6.6 MB, public domain) are bundled with SHA-256 checksums
  (data/bundled_manifest.json); stored byte-for-byte (.gitattributes) because the CSVs have CRLF.
- Scripts: setup_env.sh (Python check, pinned requirements, optional pymaneuvering, data check,
  tests), smoke.sh (covering subsets of the production configs, tiny Monte Carlo, results check),
  run_all.sh (auto workers = min(cores - 1, free GB / 2), logs, steps), check_results.py,
  pack_results.sh. IPOPT banner suppressed. Development scripts archived in experiments/dev.
- Local validation: 10 tests; e00 (MMG vs paper) and e02 (GMS vs pymaneuvering, 1e-12); covering
  subsets of margins (5 cases, all certified, no violations; sequential planning certified at
  -25 m and -28 m in two cases where the joint plan is certified at 7.3 m and 87.3 m: window 1
  greedily centres the ship in opening 1 and leaves no safe continuation), closed loop and St. Louis.
- Certificate changed to the deployed controller: St. Louis 2020 upbound, the open-loop replay of a
  plan with 73.7 m planned clearance diverged (heading error 180 deg, 0.7-1.5 km off; integration
  tolerances 1e-7 vs 1e-9 differed by 13-185 m) while plan + TV-LQR passed at 73.1 m. The
  certificate now simulates feed-forward + TV-LQR (10 Hz, command clipped to 20 deg, rate-limited
  steering gear), which yields an admissible rudder signal (same existence proof) and is well
  conditioned; the open-loop replay is kept as a diagnostic (cert2_open, cert_true_open).
- Receding horizon: replans as soon as the ship approaches the end of its current plan (a local
  test with a replanning period longer than the horizon had let RH-4L/8L coast past their plans).
- St. Louis RH-4L (current x0.5): 31 of 39 replans infeasible between s = 1170 and 1650 m. Cause: the
  previous window ended (30 deg terminal set) heading 32 deg towards the left bank, 142 m off the
  sailing line; the bank narrows (270 -> 220 m) beyond that window; afterwards the 5 m bank margin
  could not be met (active constraint at IPOPT's point; all starts, incl. a simulated one, fail).
  A genuine myopic dead end, but the baseline should not be weakened by a loose terminal set:
  all RH windows now use the 15 deg terminal set of the full planner, and an ILOS path-following
  fallback replaces the frozen reference when no plan covers the ship. The closed-loop simulator
  now also measures bank/land clearance (grounding); failure = contact or grounding.
- RH drift: with the 15 deg terminal set RH-4L at St. Louis still drifted 150 m off the sailing line
  in obstacle-free windows (max-margin objective capped, nothing pulls back) until the next bridge
  was unreachable. Fix (practical NMPC design): stage-2 solve of every RH window also tracks the
  charted guide line through the opening centres (weight 0.05; stage 2 keeps the stage-1 clearance
  within 0.5 m). St. Louis RH-4L (current x0.5): 22/22 replans succeed, 114 s per run, clearance
  12.1 m (late line-up at Poplar Street) vs 73.9 m full horizon. Synthetic D = 2 L: OURS 10.6,
  OURS-RH 10.4, RH-8L 10.4, RH-4L 7.8 m, RH-2L contact (predicted -19 m: dead end), BLIND-RH contact.
- Envelope battery: + 10 path-following transits per scenario, U safety 0.95/1.05 (a certified
  St. Louis 2020 upbound trajectory exceeded the previous U_hi by 1.6 %; flagged by the check).
- St. Louis land layer: the IENC LNDARE layer also encodes all 15 bridge piers as small land parts
  (26-200 m2), so bank offsets stopped at the piers and the grounding check double-counted pier
  contacts. Banks are now LNDARE without pier-sized parts that intersect piers (3 abutment piers
  remain on land). Check: our plan certified 74.3 m to piers, 113.5 m to the banks.
- Final local validation: 10 tests; covering subsets of the three production configs (5 + 9 + 6
  cases, plus a St. Louis re-check with the corrected banks), aggregation, results check: CHECK PASSED.
