# Critical review of v2 / RCP before the full-scale runs (2026-12-17)

Point-by-point record: concern -> finding -> change -> evidence / open item. Details and numbers:
notes/v2_research_log.md (entries of 2026-12-17, "CRITICAL REVIEW" and after).

## Concerns raised by the user

1. **Failure definition (5 m bank vs grounding; unfinished passages).** Confirmed: the simulator counted only contact and
   grounding, so a passage that never reached the end was a success. Now failure = contact | grounding (hull touches
   land) | unfinished (experiment.run_closed_loop, `failure`, `reason`); the 5 m bank distance is a planning constraint.
   Paper and code agree (Sections 3.4 and 6.4).

2. **Solver failures excluding scenes; checker passing incomplete experiments.** Confirmed both. A navigator without a
   plan now fails every run of the case; no scene leaves the pooled rates (infeasible scenes are only flagged);
   experiments/v2/check_complete.py requires every configured case with all runs; aggregate_rcp.py --check fails
   otherwise and ignores records that do not belong to the current configurations.

3. **Baselines dominated by own variants.** Three independent competitors with the same information as RCP:
   LQG (H2-optimal feedback on the measured current; classical certainty-equivalent design), RH-CE (NMPC re-planning
   with a Gaussian-process estimate of the current), HFB (risk-optimal feedback on purified state history, no current
   sensor: the information pattern of covariance steering in random fields). HFB's free parameter was tuned on
   development scenes to its best value.

4. **Contribution of the joint optimisation over POL.** Ablation POL0 (two-step: nominal SCP plan, then the policy for
   it), paired McNemar tests RCP vs POL / POL0, per-scene significance counts, and the model-level change of nominal and
   risk-calibrated clearance (Joint* macros). Development finding: the risk-optimal feedback on the conventional V1 plans
   (POL) fails where those plans contain loops (heading +-60 deg, 350 m excursions upbound), while RCP's own plans do not;
   the decisive comparison POL0 vs RCP is in the server run.

5. **Overlooked related work (Ridderhof & Tsiotras 2022).** Verified (JGCD 45:599-610) and read: covariance steering
   through a Gaussian random field with frozen-field linearisation, convexified state-history feedback, chance
   constraints, SCP and Monte Carlo. Related work rewritten (plus Okamoto & Tsiotras 2019, iterative and output-feedback
   covariance steering, purified outputs: Ben-Tal et al. 2006, Skaf & Boyd 2010, Kotsalis et al. 2021; GP-MPC; ocean
   current estimation; preview control). The novelty claim is limited to what is new: feedback on the noisy MEASURED
   current, hull-pier clearance risk at consecutive openings, survey-calibrated errors, and the comparison with
   certainty-equivalent alternatives.

6. **Mathematical claims.** Corrected: convexity of the policy problem follows from the affine closed loop (measured
   disturbances / purified outputs), not from the Cholesky change of variables; Proposition 2 is now a variance
   decomposition with a prescient bound (the clearance no feedback on the same measurements could exceed); m_z is a
   per-item quantile, the passage-level probability is evaluated by sampling and simulation (Boole bound stated as
   uninformative); the SCP claims only local improvement (merit on the simulated trajectory, no convergence theory);
   the LQG optimality statement qualified. Rudder reserve z_d = 3 justified at passage level.

7. **Real-world benchmark too easy (wide St. Louis spans).** New experiment rcp_semireal: the measured survey fields and
   their real mismatch mapped into tight two-bridge geometry (2 geometries x known/uncertain discharge x 48
   configurations; planner calibrated without the true survey). At St. Louis, per-bridge clearances separate the
   measured bridges (Poplar Street, MacArthur) from the extrapolated ones (MLK, Eads).

## Additional weaknesses found in the review

- **Error model miscalibrated.** The along-channel correlation (e-folding 60-80 m) was an artefact of interpolating
  between transects 80 m apart: residuals of adjacent transects are uncorrelated. The main field amplitude (0.15 m/s,
  independent of the current speed) overstated the cross-channel residual 2-3 times. Recalibrated: 8.2 % / 4.1 % of the
  current speed, ell = 28 m, direction 2.3 deg, discharge 10 % (assumption).
- **St. Louis data coverage.** The surveys cover only s 1940-2440 m; MLK and Eads lie in extrapolated water.
- **Sensor model.** The speed log was exact in the simulator; now 0.05 m/s noise everywhere, and a speed-log bias acts
  consistently on the current measurement and on (u, v).
- **Rudder saturation.** Optimised policies with z_d = 2 saturated the rudder in many simulated passages (the linear
  model is optimistic there); z_d = 3 for all optimised policies.
- **Bugs found by local validation.** POL0 subproblem infeasible at rounding level; NaN merit of a diverged initial
  trajectory displacing a healthy start; non-reproducible sensor noise in nominal runs; shared plans re-solved.
- **Known-discharge result.** With the discharge known, the real pattern errors rarely make a passage fail: the coherent
  error (discharge, rotation) drives the drift. Reported as a finding (Sections 7.4 and 8).

## Open items for the server results (VERIFY markers in the manuscript)

- Ranking of information / objective / plan (LQG vs POL vs POL0 vs RCP), where RCP gains over LQG.
- HFB and POL robustness at scale; RH-CE vs RCP.
- Calibration of the risk model by family; prescient gap.
- Real-current benchmark with uncertain discharge; St. Louis measured bridges.
