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

## 2026-12-17 (cont.) — package pushed (327075d); consistency pass while the server runs

Pushed commit 327075d (research/v2) is the one the server runs. Afterwards, without touching any
code the server executes (src/, run_rcp_*.py, configs other than comments):
- aggregate_rcp.py: (i) calibration (CalibMAE, Fig. calibration) restricted to the navigators whose
  execution the risk model describes (V1, V1-STIFF, RCP0, CCP, POL, RCP). V1-LQI shares the V1 plan
  record and therefore the TV-LQR prediction, which does not describe its integral tracker; it had
  entered CalibMAE before. New macros CalibMAELQR/Policy and CalibBiasLQR/Policy (signed:
  simulated minus predicted). (ii) Infeasible-scene rule: a scene is infeasible if the best nominal
  clearance of V1 and RCP0 is negative or NEITHER returned a plan (before: either). Feasible scenes in
  which the V1 NLP found no plan are flagged (dagger, BenchNoPlan) and also excluded from the pooled
  rates, so that these stay paired; BenchInfeasibleFail reports what happens where no passage exists.
  Checked on a synthetic results file with all four scene categories. (iii) V1, V1-STIFF and POL solve
  the same NLP under separate cache keys; the report now records the spread of their plan margins
  (should be zero unless a wall-clock limit cut a solve). (iv) St. Louis planning-time macros.
- run_v2.sh: new first step rcp_calib (calib_current_uncertainty.py, ~1 min), so that the numbers of
  Section 3 are regenerated with the rest. README: build path corrected (rcp_summary).
- Manuscript: Section 6 corrected against the code (POL uses one station per block; failure =
  contact with pier, closed span or bank, the 5 m bank margin is a planning constraint; which
  navigators the risk model predicts; navigator sets at St. Louis and for V1-RH / z = 1, 3; the
  per-station noise assumption 0.07/sqrt(8) and the actual 4-15 samples per station). Discussion and
  conclusions: planning times from macros instead of "about a minute" (KVLCC2 and St. Louis take
  longer); hull-averaging statement corrected (averaging reduces sway forces but the point model
  omits yaw moments from current gradients). A VERIFY comment placed mid-line had commented out the
  pooled-rate sentences of Section 7.2; found with the macro-coverage check and fixed. Layout: vessel
  table (352 pt too wide), method diagram, Eqs. (7) and (9) fixed. Build: 40 pages, no undefined
  references, 54 pending numbers.

## 2026-12-17 (cont.) — CRITICAL REVIEW before the full runs (user request); package redesigned

Prompted by the user's review points; nothing of the pushed 327075d package was run at scale.

**Protocol defects found and fixed**
- Failure definition: the simulator counted only contact/grounding; an UNFINISHED passage counted as a success. Now
  failure = contact | grounding (hull touches land) | unfinished (experiment.run_closed_loop); the 5 m bank distance is a
  planning constraint only (paper and code now agree).
- Planning failures ("no plan") silently removed the scene from the pooled rates (and the earlier fix only flagged them).
  Now a navigator that cannot plan fails every run of the case; NO scene is excluded (infeasible scenes are flagged only).
- The aggregator dropped failed (exception) cases silently and --check only tested that macros existed. New
  experiments/v2/check_complete.py expands every config exactly as the runner and requires an ok record with n_mc runs per
  case; aggregate_rcp.py --check fails on any missing/failed/short case.
- Statistics: exact McNemar tests on paired runs (Holm over the comparisons with RCP); in the swap and measured-error
  experiments the configuration (current field) is the unit (sign / Wilcoxon tests across configurations).
- V1, V1-STIFF and POL re-solved the same NLP separately (timing-dependent differences possible): now one shared V1 plan
  per scene; RCP0/POL0/CCP/RCP share one nominal SCP plan (CCP/RCP/POL0 start from the cached RCP0 plan).

**Error model re-calibrated (major)**
- The along-channel correlation of the survey residuals (e-folding 60-80 m) was an artefact of interpolating between
  transects 80 m apart: residuals of ADJACENT transects are uncorrelated (corr -0.15..0.15). The along-channel correlation
  length is below the transect spacing; across the channel (dense ensembles) e-folding 30-50 m (SE ell 28 m).
- The main field amplitude 0.15 m/s (both components, independent of the current speed) was 2-3x the measured
  cross-channel residual and gave still-water scenes a 0.15 m/s random current. New calibrated model (relative to the
  current speed, RMS over the 6 pairs): along 8.2 %, across 4.1 %, ell = 28 m isotropic, direction 2.3 deg (uniform
  cross-channel residual as rotation), speed scale 10 % (discharge uncertainty, assumption), floor 0.02 m/s.
- calib_current_uncertainty.py now writes pooled and leave-one-survey-out statistics (loo_model) and the adjacent-transect
  correlation; run_v2.sh step rcp_calib runs it first.

**Literature (verified by DOI)**: Ridderhof & Tsiotras (2022, JGCD 45:599) already do chance-constrained covariance
steering through a Gaussian random field with frozen-field linearisation, convexified causal state-history feedback,
Boole-allocated chance constraints and SCP + Monte Carlo. RCP's genuinely new elements: feedback on the noisy in-situ
MEASURED current (GNSS - log), survey-calibrated river-current errors, hull-to-pier clearance outputs, the bridge-passage
problem and the comparison with certainty-equivalent alternatives. Convexity of the policy SOCP comes from the affine closed
loop (purified outputs / disturbance feedback), NOT from the Cholesky change of variables; Prop. 2 is now a variance
decomposition giving the prescient (irreducible-risk) bound min_i (c_i - z sqrt(kappa_i)).

**New independent baselines (same information as RCP)**
- LQG: TV-LQR + H2-optimal causal current feedback (policyopt.optimize_policy_h2; least squares per measurement column).
- RH-CE: certainty-equivalent NMPC: V1 planner re-planned every L with the predicted current corrected by the GP
  posterior mean of the measured errors (bridgenav.mpcce). ~120 s per GMS run locally.
- HFB: risk-optimal feedback on PURIFIED STATE HISTORY, no current sensor (policyopt.optimize_policy_meas,
  trackers.HistoryPolicyTracker) = the Ridderhof & Tsiotras information pattern. Finding: in the linear model the state
  history is very informative and the optimal gains are huge (|L| up to ~800); with exact sway measurements the policy
  destabilised in simulation (rudder saturation breaks the purification). With realistic speed-log noise (0.05 m/s, now
  in the simulator for ALL navigators and in the linear model) and purification with the APPLIED feed-forward, the runs
  pass; robustness to model mismatch is the open question the benchmark answers.
- Ablation POL0 (two-step: RCP0 plan, then policy; RCPConfig.freeze_plan) isolates the joint optimisation.
- Single dev scene (GMS D=3L +0.4, 2 runs): predicted contact V1 14 %, LQG 0.08 %, POL/RCP ~0 %; q05 4.3 m (LQG) vs
  7.8-7.9 m (POL, RCP); RCP risk margin 8.3 vs POL0 7.8 m. => most of the gain is from feeding back the measured current
  at all; the risk objective improves the tails; the joint optimisation adds little here.

**Benchmarks redesigned**
- St. Louis surveys cover only s 1940-2440 m (Poplar Street; MacArthur 100 m beyond); MLK and Eads are 1.3 km upstream
  where the "measured" field is the first cross-section held constant -> per-bridge clearances recorded; measured bridges
  reported separately; the swap planner uses the leave-one-survey-out error model.
- New experiment rcp_semireal: the measured survey fields and their real mismatch mapped into the tight synthetic
  geometry (GMS, Delta 0.5L, W 4B): variant real (D=3L, measured speeds; D=2L downbound is infeasible at 1.9 m/s) and
  tight (D=2L, fields rescaled to 1.11 m/s); 6 pairs x 2 directions x 4 lateral placements = 48 configurations each.
- Robustness: + direction 5 deg, speed-log bias (2 %, 1 deg), field/ell factors relative to the calibrated model.

**Local validation (GMS, calibrated model, 30 paired runs; z_d = 2, before the POL0 fix)** per scene failures
(D/L, Uc/U): V1 / LQG / HFB / POL / RCP0 / CCP / RCP
  2 -0.3:  7 / 0 / 20 / 6 / 0 / 0 / 0      2 +0.4: 8 / 0 / 14 / 2 / 8 / 6 / 1      2 +0.8: all 30 (no passage)
  3 -0.3:  2 / 0 / 2 / 9 / 0 / 0 / 0       3 +0.4: 4 / 0 / - / 0 / 0 / 1 / 1       3 +0.8: 13 / 5 / 6 / 1 / 13 / 17 / 1
ILOS fails (22-30/30) in every scene; V1-LQI 0-11. Calibration (risk model): tracking-law family bias -0.4 points,
policy family +8.2 points (optimistic). Findings and fixes:
- POL0 returned no policy: the plan's rudder sits on the 20 deg planning bound, and "dv == d" plus "|dv| <= 20 deg" is
  infeasible at rounding level (Clarabel failures). Fixed (bound dropped when the plan is frozen).
- POL / HFB fail where the model predicts ~0: the failed runs all saturate the rudder (35 deg) and fail at bridge 1.
  The per-interval rudder chance constraint with z_d = 2 is far too loose for a passage of ~50 effectively independent
  intervals; z_d = 3 (Bonferroni, ~10 % saturation risk per passage) for all optimised policies. Tuning runs (RCP, 4
  scenes): z_d = 3 fewer failures (0 vs 0-1/30), lower peak rudder, better q05 in 3 of 4 scenes.
- HFB fragile: 7-13/20 failures in every robustness truth (rudder saturation; model-error amplification). Model-error
  floor of the purified measurements tuned on development scenes (hfb_floor).
- RCP nominal phase: a diverged "track" initialisation (finite but absurd: heading -975 deg) produced a NaN merit that
  then won the comparison with the healthy start (NaN comparisons are false). Fixed: sanity check of the start, starts
  with non-finite merit skipped, "no plan" if none succeeds (seen upbound at U_c/U = -0.68, real-current benchmark).
- Real-current benchmark, KNOWN discharge (12 configurations, n0 = 0, 4 runs): no failures for any navigator, V1
  included; min clearances V1 0.3-11 m vs RCP 0.7-11 m. The measured pattern errors alone are small; the coherent
  speed-scale (discharge) error is what makes plans fail. Added discharge "uncertain" (10 % scale error per run,
  planner told) as a second case of the experiment.
- LQG (classical H2 current feedback, same information) is the strongest competitor: 0 failures in 4 of 5 feasible
  scenes. Provisional: RCP ~ LQG overall; the measured-current information is the decisive element.
- POL fragility diagnosed (not a bug): the V1 UPBOUND plans are "loop" plans (heading up to 60 deg off the reach,
  330-350 m lateral excursion; along-path ground speed upbound ~0.6 m/s there). Linearised around such plans, the
  risk-optimal feedback gets gains ~4x LQG's and its feed-forward peaks at 60-118 deg in simulation (LQG 26-29 deg)
  -> saturation -> 7-10/30 failures, unchanged with z_d = 3. On a well-conditioned V1 plan (downbound, 23 deg) POL is
  fine (0/30). RCP's own plans have no loops: RCP z_d = 3 0/120 in the four tuning scenes. => a risk-optimal feedback
  needs a plan designed for it (evidence for the joint design; POL0 is the decisive comparison).
- HFB model-error floor (tuning, z_d = 3): floor 0: 13/60, floor 1: 5/60, floor 3: 3/30 (hardest scene) failures.
- KVLCC2 D = 4L (N ~ 187 stations): POL design 87 s / ~0.7 GB, HFB 171 s / ~1.3 GB (python heap) -- once per scene.
- Tuning summary (GMS, D = 2L/3L, U_c/U = -0.3/+0.4, 30 runs each, failures): LQG 0/120; RCP z_d=2 2/120, z_d=3
  0/120; POL z_d=2 17/120, z_d=3 17/120 (all upbound, loop plans); HFB z_d=3 floor 0 16/120, floor 1 7/120,
  floor 3 5/120 -> HFB_FLOOR = 3 (the competitor's best), Z_D = 3. In these scenes LQG and RCP are equally good; any
  difference must come from the harder scenes (strong following currents, KVLCC2), which the benchmark covers.
- Clean ablation: CCP, POL0 and RCP re-ran the nominal phase from RCP0's plan and improved it further (smoke: POL0
  nominal 11.90 m vs RCP0 11.48 m), so they did not start from exactly RCP0's plan. Now a given plan is used as it is
  (nominal_iters = 0): POL0 11.473 m vs RCP0 11.476 m (re-simulation only).
- Confirmation run (z_d = 3, HFB floor 3, POL0 fixed; 30 runs): RCP 0/30 in all five feasible GMS scenes (D = 2L, 3L;
  -0.3, +0.4, +0.8), including D = 3L +0.8 where the first validation had RCP 1/30 and LQG 5/30.
- CONFIRMATION RUN (final settings: z_d = 3, HFB floor 3, POL0 fixed, robust nominal phase; GMS D = 2L/3L x
  -0.3/+0.4/+0.8, 30 paired runs; D = 2L +0.8 has no passage: all fail). Failures over the 5 feasible scenes:
  V1 30/150, RCP0 21/150, CCP 24/150, POL 18/150, HFB 10/150, LQG 5/150, POL0 3/150, RCP 0/150; 5 % clearance
  quantile: RCP 2.9 m, POL0 2.2 m, LQG 0.3 m, others 0. Hardest scene (D = 3L, +0.8): V1 13, LQG 5, HFB 5, POL 1,
  POL0 3, RCP 0 (of 30). Paired RCP vs LQG: 5 vs 0 discordant runs (p ~ 0.06, not significant at this size).
  => ordering: current feedback decisive (LQG, POL0, RCP << V1); without a current sensor worse (HFB); the risk
  objective needs a suitable plan (POL on V1 plans 18/150) and with it improves on LQG (POL0, RCP); the joint design
  adds a further margin (RCP vs POL0). To be confirmed at scale (server: 2400 paired runs per navigator).
- Local smoke of the complete package (cover mode, all 7 experiments): every case ok, completeness check passed,
  aggregation CHECK PASSED (278 macros); missing paper macros are cover-mode combinations only.
- Real-current benchmark, UNCERTAIN discharge (tight variant, 12 configurations x 6 runs): failures V1 5/72 (in 3
  configurations), LQG 1/72, POL0 0/72, RCP 0/72; 5 % clearance quantile 0.0 / 0.9 / 1.8 / 3.0 m. Same ordering as
  the synthetic benchmark, with measured (non-Gaussian, out-of-sample) pattern errors.

## 2026-12-17 (cont.) — FULL V2 RESULTS (server, commit 9ce131d from code 8ab2c69): analysis
Full write-up: notes/v2_results_analysis.md; numbers: experiments/v2/analyse_v2_results.py (raw records only).
- Integrity: 3,971/3,971 cases complete (23 no-plan cases kept as failures); summaries re-generated locally are
  identical; the 48 robustness cases reused from the benchmark (V1, HFB under sensor-noise truths) are valid
  (scene-keyed seeds, no current sensor in either) and identical; 12 independently simulated overlaps bit-identical.
  HFB's policy SOCP was infeasible in GMS D3 upbound (falls back to V1 there: 14 of its 37 feasible failures).
- Feasible scenes (23; GMS D2 +0.8 flagged infeasible: everyone fails 89-100 %): failures of 2300 V1 193, RCP0 152,
  POL 61, HFB 37, LQG 27, POL0 16, RCP 5 (GMS 0, KVLCC2 5). RCP vs LQG 27:5 (p 1e-4), vs POL0 15:4 (p 0.02) -- but
  concentrated in GMS D3 +0.8 (16:0 and 15:0); without it 11:5 and 0:4. Scene-level q05: RCP > LQG in 21/23 scenes
  (median +1.7 m); RCP vs POL0 12:6 (+0.1 m), RCP vs POL 14:9.
- Mechanism: the coherent error (2.3 deg direction above all) causes the drift; feedback that anticipates it removes
  most of the risk, whether from the measured current (LQG) or from the drift history (HFB ~ LQG once its infeasible
  scene is set aside). Risk objective > H2 objective when the plan suits it (POL vs LQG downbound 3:22) and breaks
  down on the upbound loop plans (54:1). Joint design keeps plan and policy compatible; no general extra margin.
- RCP's failure modes: rudder saturation on the tanker (all 5 failures, rudder > 20 deg for 51-74 % of the passage);
  speed-log bias (2 % / 1 deg: RCP 65 % at +0.8, worse than V1 50 %, HFB 18 %); unmodelled field structure (x2
  amplitude, band-limited field: everyone degrades, RCP still best).
- Semireal: real pattern mismatch matters with known discharge (V1 25 % / 15 %); RCP best or tied (0.4 / 4.2 / 0 /
  0 %), POL equal; low power at configuration level; predicted risk 2-4x too low with real cross-regime errors.
  St. Louis: no contacts by anyone; failures only in the 2024 high-water upbound scene (propulsion limit).
- CORRECTIONS to earlier local conclusions: RCP 0/150 -> 5/2300; history feedback is not "worse and fragile"; known
  discharge does not remove the real-error failures. Manuscript statements in 07/08 to revise (list in the analysis).
- Recommended next direction (not started): bias-aware fusion of measured current and drift history in the risk-
  optimal design; then a passage-level rudder budget; evaluation by difficulty sweeps instead of a fixed grid.

## 2026-12-17 (cont.) — literature reassessment (user-supplied papers) — notes/v2_literature_reassessment.md
Read in full: Zuo et al. 2026 (OE 352:124509, AIS behaviour at the Nanjing Yangtze River Bridge; in refs.bib),
Rose et al. REVISE (arXiv 2411.13369 / ACC 2025; in refs.bib), Wang et al. 2025 (OE 328:121074, EF-NMPC = EKF
identification + fixed-time disturbance observer + NMPC; not yet cited).
- Thesis adopted for the narrative: pier-contact risk is an information-and-allocation problem (coherent current
  errors seen too late by tracking; anticipate them from measured current or drift; allocate corrective authority to
  the openings; residual risk is then information-limited: RCP within 0.5 m median of the prescient bound).
- Positioning: HFB = the state-history controller class of Ridderhof & Tsiotras / REVISE (with our risk objective);
  field linearisation is not our bottleneck (dispersion 1-4.5 m << ell 28 m), vehicle/actuator nonlinearity is;
  [W] represents certainty-equivalent, mean-tracking-error control (IAE/ITAE) -- our objective is the tail clearance
  at the piers; AIS funnel in [Z] (95 % lane 240 -> 90 m at the span) is a parallel and a testable prediction, not
  evidence.
- Recommended (not started): (1) narrative/analysis changes, margins primary; (2) fused current + drift-history
  design with log bias in the error model; (3) operating-envelope sweep in the discriminative regime with RH-CE at
  full power; (4) saturation reporting and cheap mitigation.

## 2026-12-17 (cont.) — fresh look: information robustness, new competitor, envelope (local; server on hold)
Organised in manuscript/ (README, paper.md, findings.md F1-F13, literature.md, experiments.md).
- Literature sweep (verified): IMO MSC.96(72) speed-log limits (2 % or 0.2 kn, ideal conditions; athwartship
  optional); Pollard & Read 1989: calibrated misalignment < 0.2 deg / scale < 0.3 %, day-to-day 1 deg / 2 % ->
  our log_bias truth is a TYPICAL uncalibrated state. Competitor classes: stochastic MPC with fixed feedback
  (Hewing & Zeilinger 2018), observer+NMPC (Abdelaal 2018), tube MPC; chance-constrained SCP (Lew 2020). No prior
  work on consecutive openings under current uncertainty; Yao et al. 2026 (Ocean Eng 377) still to read.
- New formulation (src/bridgenav/infoset.py): augmented error (W, log scale b, misalignment eps); measured
  current, purified drift history, fused; closed-form evaluation under a fixed bias; prescient bounds per set.
  The closed form reproduces V2's log-bias simulation (RCP 61 vs 65 %, POL 38/43, LQG 33/38, HFB 20/18, V1 57/50
  at D3 +0.8); exception: V1 loop plans upbound (LQG 1 % vs 32 %).
- New navigators (run_rcp_bench INFO_FAMILY): FUS-RCP, HIST-RCP, FUS-V1 (trackers.FusedPolicyTracker) and CC-LQG
  (RCPConfig.fixed_policy="h2": plan tightened for the fixed H2 feedback, rudder reserve softened).
- Local pilots, 5 GMS scenes x 100 paired runs (seeds = V2; V1/RCP runs reproduce the server exactly), failures
  of 500 nominal / under log bias: FUS-RCP 0/1, RCP 0/74, HIST-RCP 1/3, CC-LQG 18/97, LQG 25/94, HFB 26/31,
  FUS-V1 38/28, POL 42/69. FUS-RCP has the largest 5 % clearance in 4/5 (nominal) and 5/5 (bias) scenes.
- Variance decomposition (mechanism_decomp.py): coherent part 79-89 % of the binding-item variance under
  tracking; LQG leaves 1.5-3.8 m coherent sd at the piers vs 0.4-1.8 m for risk-optimal designs (allocation).
- Model-predicted operating envelope (GMS D3, Uc at 1 % risk): LQG 0.53 U, RCP 0.75 U (0.55 U under log bias),
  FUS-RCP 0.77 U (0.75 U under bias).
- Server additions prepared, ON HOLD: scripts/run_v2_info.sh + configs rcp_info_bench / rcp_info_robust /
  rcp_sensor / rcp_envelope / rcp_info_semireal (2088 cases, ~30 core-h; plans linked to the V2 caches for
  pairing); check_complete.py --set info. Still to write: the E1-E4 aggregator.
- Bug found and fixed in my own script: result files named with one decimal of Uc/U (0.85 overwrote 0.8);
  re-run; all names now two decimals.

## 2026-12-17 (cont.) — programme review, aggregator, smoke; pushed for the server run (user request)
- Evidence standards taken from the three papers (factorial ablation as in REVISE; component validation and
  parameter sweeps as in Wang 2025; replication across conditions and analysis choices as in Zuo 2026) and
  applied to the whole programme (manuscript/experiments.md: claim map, factor map, gaps, pre-specified plan).
- Gaps closed without redesign: RH-CE at full power in the envelope and under the day-to-day log error; design-
  prior sensitivity of FUS-RCP (rcp_prior); rudder reserve z_d = 4 on the tanker (rcp_reserve); width sweep
  (rcp_envelope_width); closed-form study on all 24 scenes (analytic step). Additions: 2,354 cases + analytic,
  about 50 core-h; all synthetic additions share rcp_bench's plan cache (paired with V2 run by run).
- experiments/v2/aggregate_info.py: claim-organised report (sections A-G) with the pre-specified comparisons
  (B1-B6, I1, I3; Holm), envelope crossings and figure.
- Minimal local smoke (GMS D3 +0.8, 2 runs per case, cached plans; every addition path incl. RH-CE under log bias,
  z_d = 4, width 4.5B, one semireal configuration, the analytic step): all cases ok, AGGREGATE OK. 28 tests pass.

## 2026-12-17 (cont.) — server results of the additions (56f8fcc): analysis — notes/v2_info_results_analysis.md
- Integrity: 2,354/2,354 cases; local `aggregate_info.py --check` reproduces the server's report exactly.
- Pre-specified B1-B6 all as expected:
  - FUS-RCP = RCP nominally;
  - FUS-RCP >> LQG;
  - CC-LQG ~ LQG, and RCP > CC-LQG (Holm p = 0.03);
  - HIST-RCP >> HFB;
  - FUS-RCP >> FUS-V1.
- Envelope at 1 % risk: LQG/CC-LQG/RH-CE 0.53 U -> RCP/FUS-RCP 0.81 U (simulated; model 0.75).
- Log misalignment is the hazard: at 3° RCP/LQG/POL/CC-LQG fail 300/300; FUS-RCP fails 5.
- Tanker saturation removed by z_d = 4.
- Against us: real survey errors. RCP is still best (22 vs LQG 101; 17:5 configurations) but FUS-RCP fails
  47, and its risk is under-predicted 23x. History designs fail only at the second bridge.
  - Cause: the real residual is correlated at 100–300 m along the channel, the bridge spacing, and the error
    model has no term for that.
- Findings re-graded (F4, F13 established; F7, F8 restricted to model-consistent errors; new F14-F16).
- Extra tables: experiments/v2/analyse_info_results.py.
- Verdict on "toy / not SOTA": rigorous but stylised scenario layer; best performer on this problem by a
  wide margin; novelty in formulation, bound and insight rather than control theory.
- Recommended: error model with a between-bridge scale (small); physics-based flow at the openings (2D
  shallow water, medium-large); reframing (writing). Awaiting the user's decision.

## 2026-12-17 (cont.) — follow-ups: between-bridge error term (pilot) and a shallow-water benchmark (prepared)
- **The direction error at St. Louis varies along the reach.**
  - Lane-mean cross-flow residuals (4 lanes, 7 transects per survey pair) were fitted by maximum likelihood
    (`experiments/v2/calib_rotation_scale.py`; `src/bridgenav/errfit.py`, exact lane factorisation).
  - Result: global 0°, mid-scale 2.0° at a 200 m correlation length (95 % 80–300 m), local 1.4°.
  - Likelihood ratio against one global rotation (the V2 model): 26.7.
  - The speed error has no such term (p = 0.28).
  - Correction to the analysis note: the adjacent-transect correlation of the raw residual is about 0, so the
    100–200 m gridded correlations quoted there are weak evidence. The lane-mean profiles are the right
    statistic.
- **Error model.** The planner's model gains `sd_dir_mid_deg` / `ell_dir`:
  - `stochlin.CurrentErrorModel.cov`;
  - truth sampler `uncertainty.PerturbedCurrent`, whose extra random numbers are drawn last, so V2 seeds are
    unchanged;
  - RH-CE estimator, posterior mid-scale rotation.

  Keys enter the plan cache only when the term is used, so V2 runs are unchanged. Tests: tests/test_midscale.py.
- **Local pilot** (8 real-error configurations where V2 designs failed, 240 runs paired with V2): HIST-RCP
  45 → 1 failures, FUS-RCP 25 → 13, RCP 11 → 7. FUS-RCP still fails in one configuration that RCP and HIST-RCP
  pass. Suspected cause: real flow structure attributed to log bias. Selection on V2 failures, so the full set
  (M1) decides.
- **Shallow-water benchmark** (`src/bridgenav/hydro.py`, ANUGA 4.2.0):
  - straight channel about 275 m wide, parabolic bed (10 / 4 m), two rows of 12 x 25 m piers every 50 m;
  - inflow by discharge-weighted inlet operators (optional skew), fixed downstream level, reflective banks
    and piers; time-mean of the depth-averaged velocity on the scene grid.
  - Two bugs found and fixed in the prototype:
    - sliver triangles from refinement zones 0.5 m from the banks forced a time step about 50 times too small;
    - anuga passes coordinates relative to the mesh corner to quantity functions and stores centroids that
      way, which shifted the bed and the output.
  - Corrected prototype (27k triangles, 0.9 s wall per simulated second):
    - jets of 3.2–3.5 m/s through the spans at a 2.2 m/s section mean;
    - pier wakes about 250 m long, nose deflection up to ±0.4 m/s;
    - about 0.23 m/s of vortex unsteadiness around the time mean.
  - Scenarios set to section means of 0.40 / 0.50 U downbound and 0.30 U upbound, because the spans run about
    1.55 times faster.
- **Server follow-ups (`scripts/run_v2_followup.sh`)**, analysis plan in manuscript/experiments.md section E:
  - M1: real errors with the mid-scale model;
  - M2: synthetic mid-scale truth and planner;
  - H0: 39 flows;
  - H1: navigation in the members' flows, 12 navigators, planner calibrated leave-one-member-out.

  Aggregator: `experiments/v2/aggregate_followup.py`. Local smoke tests of M1 and M2 pass (12 cases); the
  hydro smoke is in progress.

## 2026-12-17 (cont.) — code review before the follow-up server run: fixes and a correction
- **Four reported issues, all real and fixed:**
  - completeness counted lines: now case by case, including run counts and flow fields;
  - a failed flow did not stop the pipeline: it now does, with atomic writes;
  - observed/expected ratios used a 1e-9 floor: now only runs with predictions, with no-plan cases separate;
  - hydro members reused the same draws in every scenario: each scenario now draws its own.

  The same dependence affects M1: 192 configurations come from 3 surveys, so p values are descriptive and
  claims need the same direction in all three survey pairs.
- **Independent review (subagent; verified before acting):**
  - The direction-error fit assumed independent local parts, but the lanes overlapped.
  - The pooled fit used three survey pairs, of which one is the sum of the other two.
  - **Correction:** the St. Louis evidence for the mid-scale term is moderate (bootstrap p 0.030 / 0.045 / 0.17
    over the three independent pair choices; estimates 1.6–2.4° at 150–200 m), not "LR 26.7, p 2e-6". The
    earlier number is in commit 6240a5d's message and is superseded.
  - The straight-channel ensemble produced at most 0.3° of direction error, below the planner floor. The
    members now also get a changed river bed (random shoals and scour, sd 1.0 m; 0.75 m gave a 1.3° rotation over
    about 125 m in a local mini-ensemble, below the St. Louis size), the physical source of
    survey-to-survey direction errors.
  - The along and cross components of the hydro model get their own lengths. The report flags scenarios
    where the floor dominates.
  - M1 shares V2's plan cache. Hydro plans are shared across members, and each hydro case checks its
    geometry against the flow field's.
  - The upbound inflow margin now follows the flow direction.
  - Small p values print correctly.
- **Model budgets.** M1 and M2 keep V2's short-range field and only restructure the rotation:
  - M2: 2.3° varying over 200 m instead of V2's global 2.3°;
  - M1: leave-one-out fits, e.g. truth 2016: 1.17° global + 2.38° mid-scale against V2's 3.08° global.
- **Caveat on the pilot:** it used the first version of the fit (overlapping lanes, field reduced). The
  server run uses the corrected models.
