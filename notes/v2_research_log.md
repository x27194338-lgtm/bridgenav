# v2 research log (branch research/v2)

The v1 suite (tag `v1-server-run`, commit fde7dcc) is running on the server and stays untouched;
all v2 work lives on branch `research/v2` in new files (experiments/v2/, notes/v2_*.md, new
modules) so that v1 results remain interpretable and reproducible.

## 2026-12-16 — PI reassessment and change of focus

**Critique of v1 as a paper.** v1 = joint kinodynamic planner (max-min clearance OCP) +
closed-loop feasibility certificate + kinematic outer bound, compared with ILOS, receding-horizon
and decoupled planners on synthetic two-bridge scenes and St. Louis. Weaknesses for an SCI paper:
(i) the planning contribution alone is incremental (NMPC/trajectory optimisation with exact
footprints exists; "longer horizon is better" is expected); (ii) the outer bound rests on an
empirically estimated kinematic envelope (Assumption A) and ignores yaw inertia, so it is loose
exactly where coupling matters; (iii) the 900-case margin sweep is a parameter study without a
theory that predicts it; (iv) the scientific question (what makes consecutive openings hard,
and how much spacing an offset needs in a current) is not answered, although it is what design
codes and pilots need (no code relates offset, spacing, current and manoeuvrability; lit_C).

**New central question.** What governs the navigability of consecutive bridge openings in a
river current, and how much spacing does a given offset require for a given ship and current?
Planned answer: a manoeuvring theory (Galilean decomposition -> time compression + crab
decomposition, notes/v2_theory.md) whose predictions are tested with certified optimal control
on designed synthetic cases and on the measured St. Louis harbour currents, with consequences for
spacing rules (GB 50139 time-based rule vs length-only rules) and for the look-ahead that
autonomous navigators need. The v1 planner/certificate become the measurement instrument.

**Novelty check (OpenAlex/SciSpace, 2026-12-16).** Prior spacing work is code discussion
(Min 2006 Port & Waterway Eng. W2353437489; Peng 2008 Port & Waterway Eng.), effective width of
adjacent skewed bridges (Liu et al. 2019), single-bridge span sizing by ship domain or fast-time
simulation (Frandsen et al. 1991 TRR; Hutchison et al. 2003; Kite et al. 2021 IABSE
doi:10.2749/christchurch.2021.0581; Son et al. 2020 JMSE doi:10.3390/jmse8050331), and evasive /
lateral-shift manoeuvre distances for collision avoidance or mooring (Merz 1973
doi:10.1002/j.2161-4296.1973.tb01163.x; Kwik 1989 OE doi:10.1016/0029-8018(89)90048-6;
Tokarev 2022 doi:10.37890/jwt.vi73.328; Gil et al. 2019). None derives a spacing criterion from
ship dynamics with current, or the crab induced by repositioning in an along-channel current.

## 2026-12-16 — first tests of the theory (local, small)

1. Minimum repositioning times (experiments/v2/repositioning_time.py; results/v2/tS_*.json):
   see notes/v2_theory.md section 3.
2. Spacing sweep, GMS, Delta = 0.5 L, W = 4B (m0 = 14.25 m), U_c = 0, +1, -1 m/s
   (experiments/v2/dev_sweep_D.py; results/v2/dev_sweep_D_gms_off05_w4.json); all three starts
   agree on each case:

   | D/L | 1.5 | 2 | 2.5 | 3 | 4 | 5 | 6 |
   |---|---|---|---|---|---|---|---|
   | still | 9.35 | 10.79 | 11.76 | 12.52 | 13.59 | 14.10 | 14.25 |
   | down 1 m/s | 3.16 | 6.68 | 9.03 | 10.72 | 12.84 | 13.63 | 13.98 |
   | up 1 m/s | 9.71 | 12.05 | 13.24 | 13.76 | 14.25 | 14.25 | 14.25 |

   Pure time compression (map D to the still-water spacing with the same free time) predicts the
   downbound margins within 0.05 m for D >= 4L but grossly over-predicts them at D <= 3L
   (e.g. 2L: predicted ~10.2, found 6.68). Diagnosis: the repositioning crab (theory section 1b),
   which makes oblique crossings expensive in any current; added to the theory.
   Also: at D = 6L, Delta = 1L in still water the NLP keeps 14.16 of 14.25 although the strict
   steady-to-steady threshold (L + p + D_w = 6.4 L) is not met — tiny yaw inside the openings buys
   much time, so the strict threshold is not the practically relevant onset.

3. Signed-current sweep, GMS, Delta = 0.5 L, W = 4B, D = 2, 3, 4 L, U_c = -2 ... +2 m/s
   (experiments/v2/dev_sweep_Uc.py, starts geo + geo_crab; results/v2/dev_sweep_Uc_gms.json[l],
   figure results/v2/dev_sweep_Uc_gms.png; analysis experiments/v2/analyze_dev_Uc.py):

   | D/L | -2 | -1.5 | -1 | -0.5 | 0 | +0.5 | +1 | +1.5 | +2 |
   |---|---|---|---|---|---|---|---|---|---|
   | 2 | 13.90 | 13.09 | 12.05 | 11.09 | 10.79 | 9.12 | 6.68 | 3.97 | 1.19 |
   | 3 | 14.25 | 14.17 | 13.76 | 13.17 | 12.52 | 12.07 | 10.72 | 9.18 | 7.41 |
   | 4 | 14.25 | 14.25 | 14.25 | 13.96 | 13.59 | 13.24 | 12.84 | 11.83 | 10.70 |

   - CONFIRMED (crab decomposition, theory 1b): at all 54 gate crossings the observed hull-track
     skew psi - chi equals beta_w + (U_c/U) chi with mean error +0.045 deg, max 0.67 deg,
     correlation 0.998. Downbound, short spacing forces oblique crossings (chi ~ 9-15 deg) that
     the current turns into large skew (12.3 deg at D = 2L, +2 m/s: ~22 m of a 38 m opening).
     In still water chi = 13.4 deg produces 0.04 deg of skew.
   - REFUTED (T2, interior optimum under opposing current): the margin increases monotonically
     with opposing current up to U_c/U = -0.72. The time gain lets the ship cross both openings
     almost straight (chi ~ 0), so the crab never costs margin. Theory revised: the crab penalty
     acts only where time is short, i.e. it amplifies the downbound loss.
   - Solver note: the 'sim' start of the v1 planner crawls (~1 s/iteration, restoration phase,
     lg(rg) ~ 12) for strong opposing currents at short spacing (GMS, D = 2L, U_c <= -1.5 m/s);
     with max_iter = 1500 one start can take ~25 min. Not a hang; the v1 server suite will just be
     slower on these cases (v1 margins grid includes GMS 2 m/s upbound). v2 runs: per-solve wall
     limit and geo/geo_crab starts (which always matched or beat 'sim' in these tests).

4. KVLCC2-form check (L = 200 m, U = 4 m/s), Delta = 0.5 L, W = 4B (m0 = 54.43 m)
   (results/v2/dev_sweep_Uc_kvlcc2.jsonl):

   | D/L | -1.6 | 0 | +1.6 | +3.2 |
   |---|---|---|---|---|
   | 2 | 51.70 | 48.61 | 35.25 | 17.36 |
   | 3 | 53.60 | 51.56 | 44.93 | 34.94 |
   | 4 | 54.37 | 52.73 | 49.67 | 43.22 |
   | 5 | 54.43 | 53.50 | 52.32 | 48.17 |
   | 6 | 54.43 | 54.13 | 53.56 | 51.20 |
   | 8 | 54.43 | 54.43 | 54.22 | 53.90 |

   - Crab decomposition confirmed on the second hull: corr 0.998, mean error 0.08 deg, max 0.84 deg.
   - Ground-speed spacing law D_q = L + p + U_g tau_q (tau_q from still water) holds for the GMS
     (q = 0.95: predicted 4.93 L vs 4.89 L downbound 1 m/s; q = 0.90: 4.03 vs 3.99 L) but FAILS for
     the KVLCC2 downbound (q = 0.90: predicted 2.53 / 2.94 L vs found 3.86 / 5.27 L at +1.6 / +3.2
     m/s). Diagnosis: with slack (W - B)/L = 0.54 the still-water optimum cuts corners (oblique
     crossings are almost free in still water), which the repositioning crab forbids in a current.
     Theory refined into two regimes: straight-crossing regime -> time-compression law;
     corner-cutting regime -> super-linear growth of the required spacing with current.
   - Code comparison (indicative): GB 50139 "L + 5 min of downstream travel" gives 2,360 m for the
     KVLCC2 at +3.2 m/s; the optimal-control D_95 is 6.4 L = 1,276 m (Delta = 0.5 L, W = 4B).

5. BUG FIX (v2 branch, src/bridgenav/currents_path.py): the path-coordinate current fields
   (PathGridCurrent, GaussBasisPathCurrent; used at St. Louis) projected (x, y) to the path with a
   +-300 m window around the previous query and never checked the result; a query far from the
   previous one (first steps of a new simulation after a run ended at the other end of the reach,
   random-access diagnostics) read the field at the wrong place. Fix: accept the windowed result
   only if it lies well inside the window, else search globally (_robust_project). Planner,
   outer bound and Lipschitz/field-box sampling never used this projection (unaffected); synthetic
   scenes use closed-form fields (unaffected). Effect on v1 St. Louis results, measured on
   2024 x1.0 downbound (previous run ending at the far end): closed-loop min clearance 73.8479 ->
   73.8471 m, certificate m_lo 74.2559 -> 74.2727 m -> negligible; v1 server results stand.
6. Robustness finding (E2 smoke test, GMS, D = 4L, Delta = 0.5L, U_c/U = 0.4): the full-horizon
   max-min plan + TV-LQR reaches 12.1 m nominally but makes contact in 3 of 5 runs under the v1
   current-uncertainty model (10 % speed, 3 deg direction, correlated field errors) - the plan uses
   the full planning rudder (20 deg) during repositioning, leaving little authority for feedback.
   Nominal navigability != operational navigability; to be quantified (v1 closed-loop suite, E2/E3
   perturbed runs) and discussed.

7. Ferry glide under strong opposing current (local spacing subset, KVLCC2, U_c/U = -0.6, i.e.
   2.4 m/s against 4 m/s): the optimal plan slows to 0.06 m/s over ground with headings up to
   43.5 deg - the ship holds station against the current and slides sideways (a real seamanship
   manoeuvre). Such plans are valid members of the admissible set but nearly stationary in s, so
   the spatial TV-LQR of the certificate is ill-conditioned: certified m_lo 20-25 m against NLP
   margins of 53-54 m (closed-loop deviation from the plan ~175 m), one case not certified
   (contact -2.4 m), one with a non-monotone plan time. At U_c/U = -0.3 the minimum ground speed is
   2.1 m/s and the certificate gap is ordinary (4.5 m, deviation 3.7 m). Decision: keep -0.6 in
   the grid, record min ground speed and max heading per plan (run_spacing.py), and report the
   ferry-glide regime separately; main claims are stated for transit-like passages. The monotone
   increase of the margin with opposing current (theory T1) is partly due to this: with enough
   current the ship can trade progress for lateral motion.

## 2026-12-16 (late) — v2 package and manuscript draft

- Runners: experiments/v2/run_spacing.py (E1, E1b), run_lookahead.py (E2), run_site.py (E3), all on
  the unchanged v1 planner/certificate via src/bridgenav/v2tools.py (IPOPT wall-time limits, crossing
  kinematics, crab decomposition, single-opening reference). Configs experiments/configs/v2/*.yaml;
  scripts/run_v2.sh, scripts/smoke_v2.sh, scripts/v2_prepare_data.py; README_V2.md.
- Data: May 2016 USGS survey (doi:10.5066/F71C1VCC) bundled + converted; manifest updated.
- Analysis: experiments/v2/aggregate_v2.py (tables, figures, results_macros.tex with provenance),
  fig_site.py (study area), fig_schematics.py (scene; theory figure computed from the GMS model).
- Evidence: 84 FR 20544 (2019) St. Louis closure rule read from the primary source (notes/v2_evidence.md).
- Bibliography: 58 entries; 49 fetched from the DOI registry after resolving all DOIs in OpenAlex
  (50/50 exact matches), 9 manual (standards, rules, chart, software).
- Manuscript: paper/ (elsarticle, Ocean Engineering), compiles with the local MiKTeX (natbib and lineno
  packages installed into it); numbers only via results_macros.tex; figures via \maybefig (pending
  boxes until generated); VERIFY comments mark statements to re-check on the full results.
- Decision: the paper is centred on the theory (Galilean + crab decomposition) and its tests; the v1
  planner/certificate is the measurement instrument; v1 benchmark results (decoupled, current-blind,
  outer bounds, closed loop) become a supporting section once the server returns them.
- Open: E1b/E2/E3 full results; whether the time-compression law error correlates with the
  still-water crossing angle (T3) across all offsets/widths; KVLCC2 ferry-glide certification.

## 2026-12-16 23:58 — refined spacing law (hypothesis fixed BEFORE the server results)

Local subset (results/v2/spacing_local: GMS and KVLCC2, Delta = 0.5L, W = 4B, 7 currents x 11
spacings, 153 cases) gives D_0.9 nearly linear in U_c for both hulls, but with a larger slope than
the time-compression law D_q(U_c) = D_q(0) + U_c tau_q (tau_q = (D_q(0) - L - p)/U from still water):
GMS slope ratio ~1.35, KVLCC2 ~4. The corner-cutting number K does not collapse the two hulls.
Post-hoc physical explanation: in a current the oblique still-water crossings (crossing angle chi_0
of the still-water optimum at D_q(0): GMS 6.4 deg, KVLCC2 14.8 deg) must become straight, so the
heading change of ~chi_0 at each of the two openings has to be completed before the opening, at
the steady turning rate r_ss (20 deg rudder): extra time ~2 chi_0 / r_ss.

    REFINED LAW (H-R):  D_q(U_c) = D_q(0) + U_c (tau_q + 2 chi_0 / r_ss)   for U_c > 0.

On the subset it reduces the KVLCC2 errors from 0.76-2.39 L (time-compression law) to ~0.3-0.5 L
and keeps the GMS within ~0.2 L. Because H-R was formed after looking at this configuration, the
subset is NOT evidence for it. Test protocol for the server data: evaluate H-R and the plain law on
the ten held-out (offset, width) configurations of E1 (Delta in {0.25, 1.0} L, and W = 6B for all
offsets) for both hulls, q = 0.9 and 0.95, downbound currents; report mean/max absolute errors in L
for both laws, separately for the held-out set; H-R counts as supported only if it improves on the
plain law on the held-out set for both hulls. Implemented in experiments/v2/aggregate_v2.py
(columns law2, law2_err, heldout).

## 2026-12-17 00:15 — local validation complete, package ready

- Local spacing subset: 154/154 ok; covering tests: crossflow 8/8, lookahead 14/14, site 8/8;
  aggregate_v2 --check: CHECK PASSED; tests: 13/13 (10 v1 + 3 v2, incl. Proposition 1 in the
  planner dynamics for both hulls, |delta acc| < 1e-12).
- run_spacing now evaluates the crab terms with the LOCAL current at each crossing (the oblique zone
  around bridge 2 reaches bridge 1 at short spacing): crossflow crab R2 0.77 -> 0.965, max error
  2.03 -> 0.53 deg on the covering subset.
- Preliminary look-ahead (covering subset): upbound -0.4: every horizon >= 120 s (1.9 L) keeps
  ~13.3 m vs 13.7 m full; 60 s collides; downbound 2 L (+0.4) and 3 L (+0.8) collide.
- Commit + push of research/v2 to GitHub awaits the user's approval (blocked by the session's
  safety classifier; staged content checked: no personal data).

## 2026-12-17 01:20 — reference navigator for the horizon study; plan non-uniqueness

- The E2/E3 horizon comparison used the plan-once navigator (FULL) as reference, which mixes the
  look-ahead with replanning and with the stage-2 guide-line term of the receding-horizon
  navigators (the confound the v1 review removed with OURS-RH). Added nav "Linf" (receding horizon
  with the whole passage in view, otherwise identical) to lookahead.yaml (120 cases) and site.yaml
  (189 cases); the analysis uses Linf as reference (FULL if absent). Local check (GMS, D = 4L,
  Delta = 0.5L, U_c/U = 0.4): FULL 12.11 m, Linf 11.46 m, T120 9.64 m (0.84 of Linf), L3 contact.
- Max-min plans are not unique in the approach: against opposing currents the optimal plan can
  swing far laterally before the first bridge (GMS, U_c/U = -0.4, D = 2L: lateral -85 ... +208 m,
  headings up to 54 deg) because only clearance at the bridges is rewarded; the stage-2
  (minimum-effort) re-solve failed there (IPOPT Restoration_Failed). Stage-2 failures in the local
  subset: 2/154 (both GMS, U_c/U = -0.6). E1 margins and crossing kinematics use the stage-1 plan
  at the bridges and are unaffected; closed-loop experiments use the executable plan.
- New figure experiments/v2/fig_passages.py: three optimal passages (up/still/down, D = 2L) showing
  oblique crossings with aligned hull in still water vs skewed hull downbound vs S-track upbound.

## 2026-12-17 — REFOCUS (user): V2 = methodological innovation; diagnosis of failure modes

User: V1 OURS has limited methodological novelty; the factor-study direction is too descriptive.
V2 must deliver a genuine, practically grounded methodological improvement for autonomous passage
through consecutive bridge openings in currents. Theory (Galilean/crab) becomes supporting insight.

Diagnosis (experiments/v2/diag_fragility.py, diag_failures.py; GMS, D = 3L, Delta = 0.5L, W = 4B,
v1 plan once + TV-LQR, 10 paired perturbed runs per row, v1 perturbation model):

| tracker | case | scale | direction | field | all |
|---|---|---|---|---|---|
| v1 TV-LQR | down +0.4 | 0/10 | 1/10 | 2/10 | 4/10 |
| v1 TV-LQR | up -0.3 | 1/10 | 1/10 | 5/10 | 7/10 |
| v1 TV-LQR | still | 0/10 | 0/10 | 4/10 | 4/10 |
| + integral (LQI) | down / up / still | - | - | 3 / 5 / 4 | 2 / 3 / 4 |
| + current observer (naive) | down / up / still | - | - | 7 / 5 / 3 | 6 / 4 / 3 |
| stiff TV-LQR (1 m, 1 deg) | down / up / still | - | - | 1 / 2 / 3 | 3 / 5 / 3 |

Findings: (1) the correlated local field error (0.15 m/s, 300 m) dominates; global speed-scale
errors (the crab-sensitivity mechanism) are minor at these levels; (2) failures are lateral DRIFT
built up over the last ~400 m before a bridge (dn up to 19 m, correlated with the mean unexpected
cross-current over that stretch, e.g. +0.22 m/s -> +19 m), not heading/crab errors (<= 5 deg);
(3) better feedback helps only partly (physics: ~1 min / 200 m to remove 10 m of lateral error vs
~50 s to build it at 0.2 m/s); (4) upbound is most fragile (more time to drift; tracker already
loses ~4 m against the plan without perturbation).
Conclusion for the method: a plan computed once from the nominal current cannot be made safe by
feedback alone; the ship must use what it observes (the field is correlated over ~300 m, so the
current measured on the approach predicts the current at the bridges), replan the whole passage
frequently, and budget the remaining uncertainty explicitly -> adaptive, risk-calibrated planning,
made affordable by a convex corridor formulation (notes/v2_method.md, to be updated).

## 2026-12-17 (cont.) — data calibration, closed-loop risk model, policy, new planner

**Real current uncertainty (calib_current_uncertainty.py).** Three USGS ADCP surveys at the
Poplar Street/MacArthur bridges (2016-05, 2020-08, 2024-05; mean along-channel speed 1.49, 1.17,
1.78 m/s). Prior survey scaled to the true mean speed vs true survey: residual rms 0.06-0.18 m/s
(along), 0.05-0.13 m/s (across), i.e. 4-10 % and 3-7 % of the mean speed; e-folding distance
60-80 m along and 30-50 m across the channel. Leave-one-transect-out error 0.13-0.32 / 0.11-0.19.
The v1 perturbation model (0.15 m/s per component, Fourier field with wavelengths 200-600 m,
first zero of the correlation at ~115 m) is of the same order; the measured field is rougher.

**Closed-loop risk model (stochlin.py, diag_linear.py).** Arc-length linearisation along the plan
with current-velocity and encountered-acceleration errors as inputs, TV-LQR closed loop, sensor
noise; covariance of the stacked error from the field model. Predicted vs nonlinear MC (v1 tracker,
n = 10): P(contact) 0.40/0.40 (down, all), 0.63/0.70 (up, all), 0.32/0.40 (still); scale- and
direction-only cases 0.00/0.00, 0.07/0.10. Linearisation 0.4 s. Fails only where the rudder would
saturate (stiff tracker upbound: predicted rudder sd 85 deg).

**Causal current-feedback policy (policyopt.py).** SOCP in the innovation form. Without
measurement noise: degenerate (exact cancellation, rudder sd 10^4 deg once noise is added) ->
measurement noise must be in the model (completion of squares with C + eta^2 I keeps the SOCP
sparse). With eta = 0.025-0.03 m/s per station: linear P(contact) 0.40 -> 0.01 (down),
0.63 -> 0.06-0.11 (up), 0.32 -> 0.00 (still), SOCP 10-15 s. Nonlinear MC (20 paired runs, v1 plan,
sensor 0.07 m/s per 0.5 s sample): contacts 9 -> 2, 14 -> 4, 10 -> 0; median clearance 0.9 -> 6.2,
0.0 -> 4.3, 0.5 -> 8.3 m. Max rudder reaches 35 deg (saturation explains part of the gap to the
linear prediction).

**v1 plan pathology.** The upbound v1 plan (exec stage 2, Solve_Succeeded) sails a loop to
n = 348 m with heading +-60 deg on the approach (max-min objective is blind away from the binding
opening); the TV-LQR cannot follow it (15.9 m lateral error, clearance 13.08 -> 9.18 m in the
unperturbed run). Downbound and still-water plans are tracked within 0.2 m.

**New planner: risk-calibrated passage planning by SCP (rcp.py).** Nominal phase (z = 0): from an
ILOS initial guess, 5-6 LP-like iterations, ~5 s: 12.70 m (still; v1 NLP 12.02 exec / 12.52
stage 1) and 10.41 m (down +0.4; v1 9.90). Risk phase (z = 2, policy): down +0.4 converges to a
risk margin of 5.20 m (nominal clearance 6.94 m: the plan trades 3.5 m of nominal clearance for
lower dispersion), linear P(contact) ~0, ~110 s. Generalised to block measurements/policy
(z = P W + e, innovation form on z) for long passages (St. Louis).

## 2026-12-17 (cont.) — nonlinear validation, St. Louis, and the error-model decision

**Four-method comparison (dev_compare.py, GMS D = 3L, v1 band-limited error field, 20 paired runs).**
Contacts V1 / V1+POL / RCP0 / RCP: down 9/2/9/2, up 14/6/8/1, still 10/0/9/1 -> 33/60, 8/60,
26/60, 4/60. RCP0 (nominal SCP) alone does not help; the policy does; joint RCP is best upbound
(no approach loop). Block-2 policy: 5/60 at half the time; z_d = 3: 7/60 (not better).

**St. Louis.** Nominal SCP: 74.37 m in 37 s (v1: 73.85 m executed, minutes). Risk phase with block-3
policy: 288 s. Survey swap smoke (plan 2020 -> sail 2024, nominal run): RCP 68.1 m vs V1 60.6 m
and RCP0 60.4 m. Bug found and fixed in run_rcp_site.py: a closure captured the loop variable `sd`
(seed) as the sensor noise -> spurious contacts in the first smoke.

**Error-model decision (important).** The policy kernel optimised for the v1 band-limited field
(12 modes, wavelengths 200-600 m, oscillating correlation) alternates in sign with the field's
period: it exploits the oscillation. Survey residual correlations decay monotonically to ~0.1 within
~120 m along the channel, with irregular structure (secondary maxima, negative values across the
channel only beyond ~250 m, few data pairs). Test with a monotone squared-exponential field
(ell = 50 m, e-fold 71 m, matched to the data), 20 runs (dev_se.yaml): V1 7/20 (down), 13/20 (up);
RCP planned for the band model 6/20, 8/20 (predicted risk far too optimistic); RCP planned for the
SE model 0/20, 3/20. => The policy works when its error model has the right correlation structure
and loses most of its advantage otherwise. Decision: the main error model of all experiments
(diagnosis, benchmark, St. Louis statistical, survey-swap planner) is the calibrated SE field
(0.15 m/s, ell = 50 m, scale 10 %, direction 3 deg); the band-limited field becomes a mis-specified
truth in the robustness experiment. The paper reports the dependence on a calibrated error model as a
finding and a requirement. (The earlier package version with the band model must not be run.)

**Diagnosis re-run under the calibrated SE field (10 seeds, GMS D = 3L; field_se / all_se, down/up/still):**
TV-LQR 3/6/5 and 5/8/5; LQI 4/6/8 and 4/5/8 (no consistent gain); crab compensation from a 20 s
current estimate (CO) 8/7/7 and 8/5/7 (worse in 5 of 6). Linear model, stiff gains (1 m, 1 deg): rudder
sd up to 97 deg upbound; still/down predicted P 0.32 -> 0.22, 0.41 -> 0.28. diag_failures (still,
SE): failed runs drift 8-17 m at the opening, correlated with the mean cross-current error over the
last 400 m, heading error <= ~5 deg. Section 4 of the manuscript updated to these numbers.
