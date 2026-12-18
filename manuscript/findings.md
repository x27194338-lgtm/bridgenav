# Findings

Each finding: statement, evidence (numbers and source), status, and what would change it. Sources:
- V2: server results `9ce131d` (analysis `notes/v2_results_analysis.md`).
- S: server results of the additions, `56f8fcc` (analysis `notes/v2_info_results_analysis.md`; tables from
  `info_summary/info_report.md` and `experiments/v2/analyse_info_results.py`).
- L1–L4: local studies of the earlier phase (`experiments.md` section B).
- F: server results of the follow-ups, `04105b7` (analysis `notes/v2_convergence_assessment.md`; report
  `results/v2/followup_summary/followup_report.md`). Strict rule of the amendment: a real-error claim needs
  configuration-level p < 0.05 and the same direction in each of the three survey pairs.

"Feasible scenes" = the 23 benchmark scenes with a positive-clearance nominal plan.

**Re-grading after F (2026-12-18). The claim set is frozen for the paper** (C1–C7 in `paper.md`).
- F12 passes the strict rule.
- F7 stays restricted: the pre-stated condition for restoring it failed (with the between-bridge model,
  FUS-RCP still fails more than RCP on real errors).
- F9 is updated: the between-bridge model makes the predicted risk on real errors honest.
- F14's remedy did not work as expected.
- New: F17 (two roles of the error model) and F18 (moderate physically simulated flows do not discriminate).

**Re-grading after S (2026-12-17):**
- F4 and F13 are now established.
- F7 holds for model-consistent errors only: it fails the real-error test (F14).
- F8 holds as a model bound only.
- New: F14 (real errors are non-stationary between openings), F15 (misalignment is the hazard) and F16
  (the bound as a go/no-go test).

---

## Mechanism

### F1. Failures come from the part of the current error that is coherent over the reach
- **V2 diagnosis** (V1 at +0.8; failures out of 100):
  - 2.3° direction error alone: 34
  - short-range field alone: 7
  - discharge scale alone: 6
  - all components together: 48
- **L2, variance decomposition at the binding piers** (5 GMS scenes, V1's and RCP's plans, tracking only):
  - The coherent part (scale + direction) is **79–89 %** of the clearance variance; direction dominates
    downbound, scale upbound.
  - Spread at the binding piers: total 4.2–10.6 m, coherent 3.8–10.0 m, field 1.8–3.5 m.
- **Scaling.** Coherent drift grows linearly with distance, field-induced drift with its square root. Coherence
  dominates when the passage is long relative to the correlation length (D/ℓ ≈ 11 here).
- **Status: established.** Would change if real cross-regime errors (semireal) turned out dominated by
  short-range structure; the semireal survey pairs suggest the opposite.

### F2. Anticipating the coherent error removes most of the risk
- **V2** (V1 → LQG, feasible scenes): 174 runs fail only with V1, 8 only with LQG. The 5 % clearance rises by
  a median 4.2 m (better in 19 scenes, worse in 0).
- **L2.** With current feedback the coherent spread at the binding piers falls from 3.8–10.0 m to 0.2–1.8 m
  (risk-optimal designs). What remains is mostly the cross-channel field (37–64 % of the residual variance) and
  measurement noise. These are the parts that no causal feedback can anticipate.
- **Status: established.**

### F3. Allocating the correction to the openings adds a consistent tail margin
- **V2.**
  - Same plan and information, risk-optimal vs H2 feedback, downbound and still water: 22 failures only with
    H2, 3 only with risk-optimal.
  - RCP's 5 % clearance exceeds LQG's in 21 of 23 scenes (median +1.7 m).
  - Anatomy figure: RCP's lateral spread is 1.0–1.3 m at the openings and up to 3.5 m between them; LQG's is
    a uniform 1.8 m.
- **L2, the mechanism.** At the binding piers LQG leaves **1.5–3.8 m** of coherent spread downbound, against
  **0.4–1.8 m** for the risk-optimal designs on the same scenes. The mean-square objective cancels the
  coherent drift evenly along the track; the risk objective cancels it where the clearance is decided.
- **Status: established.**

### F4. Tightening the plan around a fixed feedback is not a substitute for designing the feedback
- **L4.** CC-LQG is a stochastic-MPC-style competitor: a plan optimised for its clearance quantile under the
  closed loop of the fixed H2 current feedback. Results over 5 GMS scenes (100 paired runs each, nominal log):

  | | CC-LQG | LQG | RCP |
  |---|---|---|---|
  | failures (of 500) | 18 | 25 | 0 |
  | 5 % clearance below RCP's in | 5 of 5 scenes | | |

- In the hardest scene (D3 +0.8), CC-LQG fails 15/100: no better than LQG (16; discordant 11:10) and far
  behind RCP (0; p = 6e-5). Its model-predicted risk margin is −0.8 m, against RCP's +1.7 m.
- Upbound, CC-LQG helps more (5 % clearance 9.0 m, against LQG's 4.8 m) because its plan starts from the
  well-conditioned RCP0 plan, but it stays below RCP's 10.1 m.
- With the H2 gain fixed, no plan leaves the 3σ rudder reserve; the reserve had to be softened (exact
  penalty) for the planner to run at all.
- **S, all 23 feasible scenes (2,300 paired runs):**
  - CC-LQG 18 failures, LQG 27: discordant 12:21, p = 0.16, not significant.
  - Its 5 % clearance is above LQG's in 17 of 20 scenes (p = 0.003), so tightening helps the tail a little.
  - RCP beats CC-LQG 5:18 (Holm p = 0.032), with a higher 5 % clearance in 19 of 23 scenes (median +1.1 m).
  - Envelope: CC-LQG's 1 % limit is 0.53 U, the same as LQG; RCP's is 0.81 U.
  - Real survey errors: CC-LQG 107 failures against RCP's 22 (configurations 3:16, p = 0.004).
- **Status: established.**

### F5. Joint design keeps plan and feedback compatible
- **V2.** Each two-step design fails in its own class of scenes, and RCP fails in neither:
  - risk-optimal feedback on V1's upbound plans, which loop: 55 failures, model predicted ~0;
  - feedback on the frozen open-loop plan (POL0) in the strong following current: 15/100.
- **L3/L4.** Compatibility matters for every information source:
  - Drift-history feedback fails 1/500 over 5 scenes on RCP's plan, against 26/500 on V1's plan (HFB).
  - The fused feedback fails 0/500 on RCP's plan, against 38/500 on V1's plan; 32 of those 38 are upbound,
    where V1 plans loop and POL also breaks down (38/100).
  - RCP's plan makes every risk-optimal feedback work; V1's looping plans make none of them work.
- **Status: established.** Joint design adds no general margin over a compatible two-step design (V2: RCP vs
  POL downbound 5:4).

## Information

### F6. A realistic speed-log error destroys measured-current feedback, and the closed-form model predicts it
- **Literature.**
  - Pollard & Read (1989): calibrated misalignment is below 0.2° and scale error below 0.3 %, but they drift
    by up to 1° and 2 % from day to day.
  - IMO MSC.96(72) allows 2 % of speed or 0.2 kn, under ideal conditions only.
  - Our robustness truth (+2 %, +1°) is therefore a typical uncalibrated state, not an extreme case.
- **V2 simulation** (+0.8, failures): RCP 65 %, POL 43 %, LQG 38 %, V1 50 %, HFB 18 %.
- **L1, linear model, same truth:** RCP 61 %, POL 38 %, LQG 33 %, V1 57 %, HFB 20 %. The closed form predicts
  the vulnerability quantitatively, before any simulation. Exception: upbound on V1's looping plans it
  under-predicts (LQG 1 % predicted vs 32 % simulated at D3 −0.3), the same nonlinearity limit as in F9.
- **Mechanism.** A misalignment ε adds a current error of about U·ε across the ship, constant over the
  passage. In the measured current it is nearly indistinguishable from a coherent rotation of the flow, the
  very error the feedback exists to cancel.
- **Status: established** (simulation) and **explained** (model).

### F7. Bias-aware fusion of measured current and drift history removes the vulnerability without loss
- **L1, analytic, RCP's plan, 5 GMS scenes.**
  - The fused design (log scale and misalignment as uncertain constants, prior sd 2 % / 1°) matches RCP's
    nominal margin in every scene (within 0.15 m).
  - Under the bias truth it loses only 0.2–0.5 m of margin; RCP loses 3.8–6.3 m.
  - Predicted contact probability under bias: at most 2 %, against RCP's 61 % (D3 +0.8), 4 % (D2 +0.4) and
    3 % (D4 +0.8).
- **L3, simulation over 5 GMS scenes** (100 paired runs per scene and truth, same seeds as V2; V2 navigators
  from the server or simulated locally where the server has no log-bias runs):

  | | FUS-RCP | RCP | HIST-RCP | LQG | HFB |
  |---|---|---|---|---|---|
  | failures, nominal log (of 500) | **0** | 0 | 1 | 25 | 26 |
  | failures, log bias 2 % / 1° (of 500) | **1** | 74 | 3 | 94 | 31 |

  - FUS-RCP has the largest 5 % clearance in 4/5 scenes nominally and in 5/5 under bias.
  - Hardest scene (D3 +0.8): FUS-RCP 0 and 1 failures (nominal, bias) vs RCP 0 and 65 (discordant 64:0 under
    bias, p = 1e-19). The 5 % clearance is 1.8 / 1.4 m vs RCP's 1.1 / 0 m.
- **S, full scale.**
  - Benchmark (B1): FUS-RCP 5 failures, RCP 5 (1:1). Its 5 % clearance is higher in 17 of 22 scenes,
    so there is no nominal cost.
  - Log-error truths, GMS D3, 300 runs each: log_day 1 vs RCP's 65, log_gyro (3°) 5 vs 300, log_neg 0 vs 10.
    Paired p < 0.002 for each.
  - Its envelope keeps 0.81 U.
  - The prior sensitivity is graceful (F15).
- **S, real survey errors (St. Louis, 1,920 paired runs):**
  - FUS-RCP fails 47 runs, against RCP's 22. By configuration it is 5 better and 9 worse (p = 0.42).
  - The model expected 2.1 failures: a 23-fold under-prediction.
  - The vulnerability removal does not transfer to real field errors (F14).
- **F, with the between-bridge error model.**
  - Real errors (M1): FUS-RCP fails 58 runs against RCP's 34 (configurations 0:7, p = 0.016; worse in two
    survey pairs, tied in the third). Its observed / predicted ratio falls from 23 to 2.4.
  - Synthetic between-bridge truth (M2, 300 runs): 10 failures with V2's model and 6 with the right one,
    against 0 under a global rotation.
- **Status: established for errors consistent with the model. Not supported under real survey errors.**
  The claim "without loss" must be restricted. The pre-stated condition for restoring it was not met: with the
  between-bridge model, FUS-RCP still does not match RCP on real errors (F). The paper reports FUS-RCP as the
  remedy for log misalignment under model-consistent errors, with this trade-off.

### F8. The drift history carries almost all the information of an unbiased current sensor; a biased log does not
- **L1, prescient bounds on RCP's plan.** No linear feedback on these measurements can exceed these margins,
  even with every measurement known in advance:

  | information set | bound |
  |---|---|
  | unbiased current sensor | 3.2–12.0 m |
  | drift history | 3.0–12.1 m (within 0.2 m) |
  | uncalibrated log, current only | −3.4–5.0 m (loses 4.6–7.1 m) |
  | fused | 3.3–12.4 m |

- The causal policies differ more than the bounds. The current sensor reveals the coherent error at once;
  the drift reveals it only after it has moved the ship. Fusion gets the speed of the first and the bias
  immunity of the second.
- **S, analytic study on all 34 scenes.**
  - Unbiased current bound vs history bound: within 0.25 m in every scene.
  - The uncalibrated current-only bound loses 5–9 m whenever there is a current, and 0.3–0.5 m in still
    water.
  - The causal designs reach less than their bound: about 0 in still water, 1.5–2.4 m in strong following
    currents (4.5 m in the infeasible scene). This is the most that preview of the same measurements could
    add, e.g. from bridge-mounted current meters.
- **S, simulation:** the history's equivalence holds for errors drawn from the model. Under real survey
  errors the history designs fail where the measured current does not (HIST-RCP 100 failures, RCP 22;
  F14). The bound is a statement about the model, not about the river.
- **Status: established as a model result. Contradicted for real errors.**
- **Implication (revised).**
  - A ship needs either a calibrated log (≤ about 0.2°), which makes direct current feedback robust in
    every test, or a model of its log's errors plus its own drift. The second option is only as good as
    the error model.

## Prediction and its limits

### F9. The closed-form risk is trustworthy where the closed loop stays near the plan
- **V2, feasible scenes, observed / predicted failures:**
  - LQG 27 / 25.6; tracker-only and plan designs 1.07–1.18; HFB, V1-STIFF, V1-LQI about 1.5.
  - POL on looping upbound plans: 61 / 3.7.
  - RCP: 5 / 2.2 (the excess is saturation on the tanker).
- **Semireal:** real cross-regime survey errors are under-predicted 2–4×.
- **L1** extends the model's validity to sensor-bias questions (F6).
- **S, nominal truth (errors drawn from the model):** observed / expected is 0.82–1.16 for most designs,
  POL 1.28, FUS-V1 1.42. This calibration is partly self-referential, because the truth is the planner's own
  error model.
- **S, real survey errors** (1,920 runs per navigator), observed / expected:

  | V1 | RCP | POL0 | CC-LQG | LQG | HFB | HIST-RCP | POL | FUS-RCP |
  |---|---|---|---|---|---|---|---|---|
  | 1.1 | 1.8 | 2.0 | 2.3 | 2.4 | 2.8 | 3.3 | 6.5 | 23 |

  - The more a design exploits the error model's structure, the more its predicted risk depends on that
    structure being right.
- **F, real errors with the between-bridge model** (the same 1,920 runs per navigator, re-designed),
  observed / expected:

  | | CC-LQG | HFB | HIST-RCP | RCP | LQG | FUS-RCP | POL |
  |---|---|---|---|---|---|---|---|
  | V2 model | 2.3 | 2.3 | 3.3 | 1.8 | 1.9 | 23 | 2.3 |
  | between-bridge model | 0.5 | 0.6 | 0.8 | 0.8 | 0.9 | 2.4 | 2.8 |

- **F, physically simulated flows:** the predicted risk is conservative. No failures were observed; V1 was
  expected to fail 21.5 times in one scenario.
- **Status: established.**
  - Under real errors, the V2 model makes the closed form a ranking tool, not a calibrated risk.
  - The between-bridge term makes the prediction honest, i.e. conservative or calibrated, for five of seven
    designs. That result is descriptive, since obs/exp has no pre-registered test.
  - It does not make the passages safer (F17).

### F10. Actuator use is the price, and saturation the failure mode, of risk-optimal designs
- **V2.**
  - RCP and POL0 spend 18–24 % of the passage above 20° of rudder; LQG spends 8 %.
  - All five of RCP's feasible-scene failures are saturation events on the tanker; LQG passed those seeds.
  - Rudder use alone does not explain the gain: V1-STIFF uses as much rudder and fails 5.4 % of runs.
- **S, rudder reserve (tanker downbound, 600 runs):** z_d = 4 instead of 3 removes every failure (RCP 5 → 0,
  FUS-RCP 4 → 0; all discordant one way, p = 0.06 / 0.13).
  - Cost: 1.2 m of 5 % clearance on about 12 m.
  - The mean peak rudder falls from 30° to 27°, and the time above 20° from 22 % to 16 %.
- **Status: established.** Saturation is controlled by a design parameter. A hull-specific reserve
  (z_d = 4 for the tanker) is the recommended setting.

## Operating envelope

### F13. Risk-calibrated, information-robust design raises the navigable current by about 40 %
- **L5, model-predicted, GMS, D = 3L, openings 4 beams wide, following current.** Strongest current with
  predicted contact probability ≤ 1 %:

  | design | nominal log | log bias 2 % / 1° |
  |---|---|---|
  | tracking only (V1) | below 0.4 U | below 0.4 U |
  | LQG | 0.53 U | 0.51 U |
  | HFB | 0.61 U | 0.61 U |
  | HIST-RCP | 0.69 U | 0.66 U |
  | POL | 0.73 U | 0.54 U |
  | RCP | 0.75 U | 0.55 U |
  | FUS-RCP | 0.77 U | 0.75 U |

  For this ship (U = 2.78 m/s), the navigable current is about 1.5 m/s with LQG and about 2.1 m/s with
  RCP or FUS-RCP. A day-to-day log error takes RCP back to LQG's level, while FUS-RCP keeps the gain.
- **Agreement with simulation at Uc/U = 0.8:**

  | | FUS-RCP | RCP | POL | HIST-RCP | LQG | HFB |
  |---|---|---|---|---|---|---|
  | predicted | 1.5 % | 1.9 % | 3.5 % | 6.8 % | 18.7 % | 19.4 % |
  | simulated | 0 % | 0 % | 4 % | 1 % | 16 % | 12 % |

  The model is slightly pessimistic for the history designs because of their model-error floor.
- **S, simulation (100 runs per point).** Strongest current before failures exceed 1 % / 5 %:

  | navigator | 1 % | 5 % |
  |---|---|---|
  | LQG | 0.53 U | 0.64 U |
  | CC-LQG | 0.53 U | 0.67 U |
  | RH-CE (25 runs per point) | 0.53 U | 0.71 U |
  | HFB | 0.60 U | 0.71 U |
  | HIST-RCP | 0.65 U | 0.82 U |
  | POL | 0.73 U | 0.80 U |
  | RCP | 0.81 U | 0.83 U |
  | FUS-RCP | 0.81 U | 0.84 U |

  - At 0.8 U: RCP and FUS-RCP fail 0/100 [0, 3.6 %]; LQG 16/100 [9, 25 %].
  - The model predicted LQG, HFB and POL within 0.01 U. It was conservative for RCP and FUS-RCP (by 0.05 U)
    and optimistic for HIST-RCP (by 0.04 U).
  - Width at 0.8 U: at 3.5 B, FUS-RCP 12 %, RCP 19 %, LQG 43 %; at 3 B all fail (F16).
- **Status: established** (nominal log; the log-bias envelope is model-predicted only).
  The navigable current rises from about 1.5 to about 2.2 m/s for this ship: +50 %.
- **Why it matters:** it turns the comparison into an operating limit, the kind of quantity behind
  high-water closures and the Seine's water-level limits. It also makes the evidence independent of any
  single scene (F11).

## Evidence base

### F11. The failure-count lead rests on few scenes; the margin lead is broad
- **V2.**
  - 13 of 23 feasible scenes have no failures for any current-feedback navigator.
  - RCP vs LQG: 27:5 runs overall, 11:5 without GMS D3 +0.8; the scene bootstrap 95 % CI of the failure
    difference spans [−3, 60].
  - The 5 % clearance favours RCP over LQG in 21 of 23 scenes.
- **Status: established.**
- **Consequence:** margins are the primary endpoint; a difficulty sweep (operating envelope) would make the
  failure-rate evidence systematic.

### F12. Real survey errors keep the ranking; St. Louis does not discriminate
- **V2 semireal**, failure % (real / real uncertain / tight / tight uncertain geometry):
  - RCP: 0.4 / 4.2 / 0 / 0
  - LQG: 7.7 / 7.1 / 3.8 / 2.5
  - V1: 24.8 / 26.7 / 14.6 / 15.4
- Statistical power is low.
- **St. Louis:** no contacts by any navigator. High-water upbound is propulsion-limited.
- **S, all navigators, 192 configurations × 10 runs, failures:**

  | RCP | POL | FUS-RCP | HIST-RCP | LQG | POL0 | CC-LQG | HFB | V1 |
  |---|---|---|---|---|---|---|---|---|
  | 22 | 31 | 47 | 100 | 101 | 106 | 107 | 116 | 391 |

  Configuration-level sign tests (the right unit, since each configuration has one real error field):

  | RCP vs | configurations, RCP better : worse | p |
  |---|---|---|
  | LQG | 17:5 | 0.017 |
  | HFB | 19:3 | 0.0009 |
  | CC-LQG | 16:3 | 0.004 |
  | HIST-RCP | 21:2 | 0.0001 |
  | POL | 5:6 | tie |
  | FUS-RCP | 9:5 | 0.42 |

- **F, strict rule.** RCP has fewer failures than LQG, HFB, CC-LQG and HIST-RCP in each of the three
  survey pairs:

  | survey pair | RCP | LQG | HFB | CC-LQG | HIST-RCP |
  |---|---|---|---|---|---|
  | 2016/2020 | 2 | 49 | 40 | 14 | 26 |
  | 2016/2024 | 12 | 16 | 24 | 53 | 30 |
  | 2020/2024 | 8 | 36 | 52 | 40 | 44 |

  Against POL and FUS-RCP the pairs are mixed.
- **F, with the between-bridge model** (all designs re-designed):
  - failures: CC-LQG 32, RCP 34, POL 50, HFB 57, HIST-RCP 58, FUS-RCP 58, LQG 82;
  - CC-LQG improves from 107 to 32, the only effect that passes the strict rule (p = 0.013, all three pairs);
  - none of RCP's comparisons passes the strict rule (RCP vs LQG: configurations 14:5, p = 0.064; better in
    two of three pairs).
- **Status: established for RCP with the coherent (V2) error model**, the only design whose advantage
  clearly transfers to real errors. Not established for the fused and history designs (F14). With the
  between-bridge model, tightening around the fixed H2 feedback (CC-LQG) catches up with RCP on real errors.
  F17 says why the coherent model remains the design choice.

## Real errors and information (S)

### F14. Real errors change between the openings; inferring them from drift fails at the second bridge
- **Where the real-error contacts happen** (real geometry):

  | design | at bridge 2 | of contacts | at bridge 1 |
  |---|---|---|---|
  | HIST-RCP | 93 | 93 | 0 |
  | HFB | 68 | 70 | 2 |
  | CC-LQG | 84 | 105 | 21 |
  | POL0 | 85 | 96 | 11 |
  | RCP | 16 | 22 | 6 |
  | LQG | 32 | 51 | 19 |

  - History designs fail at the second bridge exclusively; measured-current feedback fails at both.
  - **Correction (2026-12-18, `experiments/v2/paper_tables.py`).** The table above assigned contacts whose
    two bridge clearances are recorded as equal (both 0) to bridge 2. Counted separately as 'not located'
    (bridge 1 / bridge 2 / not located):
    - HIST-RCP 0 / 73 / 20;
    - CC-LQG 21 / 61 / 23;
    - RCP 6 / 14 / 2;
    - LQG 19 / 32 / 0;
    - HFB 2 / 68 / 0;
    - POL0 11 / 63 / 22.
    The history design still never failed at bridge 1 among located contacts. The paper uses these
    numbers (Table 7).
- **Why.** The direction error a ship meets is most likely not one rotation of the flow.
  - Maximum-likelihood fits to the lane-mean cross-flow profiles (`calib_rotation_scale.py`) use
    non-overlapping lanes and two independent survey pairs at a time.
  - All three pair choices estimate a rotation of 1.6–2.4° varying along the reach with a 150–200 m correlation
    length, and little or no global part.
  - Against one global rotation the bootstrap p values are 0.030, 0.045 and 0.17: moderate evidence.
  - The first analysis overstated it (likelihood ratio 26.7 with a chi-square p of 2e-6), because its lanes
    overlapped and it pooled a dependent third pair.
  - The bridges are 210–315 m apart, so the rotation at bridge 2 is only partly correlated with that at
    bridge 1, and hardly with the approach.
  - The gridded correlations first quoted (0.1–0.4 at 100–200 m) rest on interpolation between transects 80 m
    apart, whose raw residuals are uncorrelated; they are superseded.
  - Drift-history inference carries what was learned before bridge 1 into the gap between the bridges,
    where it is wrong.
  - The measured current is local and sees the change on arrival.
- **Caveat.** The surveys cover 500 m, and the field is held constant outside them. In the real geometry
  the measured section begins 145 m before bridge 1, which exaggerates the approach-to-opening change. It
  does not explain the failures at bridge 2.
- **Status: established** for where the failures occur (run records). The explanation, a rotation that varies along the reach, is supported by the pilot and moderately by the survey fits; M1 and M2 test it.
- **Consequence:** a between-bridge (mid-scale) term in the error model, calibrated on the surveys, is the
  next methodological step.
- **Local pilot of that term**: the 8 real-error configurations where V2 designs failed, 240 runs paired by
  seed with V2.

  | design | failures, V2 model | failures, mid-scale model |
  |---|---|---|
  | HIST-RCP | 45 | 1 |
  | FUS-RCP | 25 | 13 |
  | RCP | 11 | 7 |

  - The no-failure control stays at 0.
  - The configurations were selected for failing, so the server run M1 (all 192 configurations) decides
    (`manuscript/evidence/pilot_semireal_mid.txt`; plan in experiments.md section E).
- **F, the remedy tested** (M1 real errors, M2 synthetic between-bridge truth):
  - The pilot's gains did not generalise. HIST-RCP improves from 100 to 58 failures (fewer in all three
    pairs, p = 0.078; not supported). FUS-RCP goes from 47 to 58, RCP from 22 to 34.
  - M2 confirms the hazard: a rotation that changes between the bridges makes every design fail more than a
    global rotation of the same size (all p ≤ 0.002), the history designs most (HIST-RCP 24 vs 1, HFB 54
    vs 26).
  - The right model does not restore HIST-RCP (24 → 18, p = 0.26).
- **Status after F:** established for where the failures occur. The between-bridge rotation is supported
  moderately by the survey fits and as a hazard by M2. Adding it to the planner's model is not a sufficient
  remedy (F17).

### F15. Log misalignment, not scale error, is the hazard; a tolerance exists
- **S, GMS D3, 300 runs per cell.**

  | log error (scale / misalignment) | RCP failures |
  |---|---|
  | 3.7 % / 0° | 1 |
  | 0.3 % / 0.2° | 1 |
  | −2 % / −1° | 10 |
  | 2 % / 1° | 65 |
  | 2 % / 3° | 300 (also LQG, POL, CC-LQG) |

- The sign matters, because the bias interacts with the offset of the openings.
- FUS-RCP: 0, 0, 0, 1, 5 failures for the same five tiers.
- Prior sensitivity:
  - A too-tight assumed prior (0.5 % / 0.25°) loses robustness to 3° (12 failures; 5 % clearance 0.3 m).
  - A wide prior (4 % / 3°) costs about 0.3 m of 5 % clearance nominally.
- **Status: established.**
- **Consequence:** a sensor requirement. The misalignment must stay below the tolerance (between 0.2° and 1°
  here; a closed-form tolerance curve is cheap to compute) for measured-current feedback. Otherwise use the
  fused design.

### F16. Beyond the prescient bound no design helps: the bound is a go/no-go test
- **S, width sweep at 0.8 U.**
  - At 3 beams every navigator fails 74–99 %, and LQG is best.
  - The prescient bound for the fused information is −0.24 m there: no linear causal feedback on these
    measurements can keep the 2σ margin.
  - At 3.5 beams the bound is +0.94 m and the risk-optimal designs separate (FUS-RCP 12 %, RCP 19 %,
    LQG 43 %).
- **Status: established** (one sweep).
- **Use:** decide before the passage whether it can be made at the stated risk with the information on
  board, which is the kind of rule behind high-water closures.

## Error models and physical flows (F)

### F17. The error model has two roles: assume coherence to design, resolve the between-bridge rotation to state the risk
- **Understating coherence costs measured-current feedback.**
  - M2, global-rotation truth, planner assuming a rotation that varies over 200 m: RCP fails 7 runs against
    0 (p = 0.016), LQG 29 against 17 (p = 0.036).
  - M1, real errors: RCP rises from 22 to 34 failures. Net, 11 of the 12 extra failures come from one
    pairing, forecast 2016 / truth 2024 (12 → 23). There the failures move from bridge 2 (11 of 12) to
    bridge 1 (20 of 23).
  - That pairing's out-of-sample model was fitted without the 2024 survey. It has no global part (2.0°
    varying over 200 m); V2's model had a global 2.4°.
  - The feedback discounted the current measured on the approach, which persisted into bridge 1. The same
    pairing gives 20 of CC-LQG's 22 and 20 of HIST-RCP's 22 bridge-1 failures under the mid-scale model.
- **Overstating coherence costs little for RCP but much for history feedback.**
  - M2, between-bridge truth: RCP 13 failures with V2's coherent model, 10 with the right one (p = 0.51).
  - Real errors (V2's model): HIST-RCP 100 failures, all at bridge 2 (F14).
- **The between-bridge model makes the stated risk honest:** obs/exp 0.5–0.9 for five of seven designs on
  real errors, against 1.8–23 (F9).
- **Why** (interpretation): measured-current feedback reads the error where the ship is. Assuming coherence
  makes it anticipate fully, and when the assumption fails it meets the change on arrival.
  - A model that understates coherence withholds anticipation where it would have paid.
  - With three surveys, each out-of-sample fit rests on one pair, and the global part is poorly determined.
- **Status: supported (exploratory; the explanation is post hoc).** Not pre-registered.
- **Consequence for practice.** Design measured-current feedback for a coherent error, and state its risk
  with a model that resolves the between-bridge rotation.
  - This combination itself was not tested. Option O1 in the convergence note would test it in closed form.
  - Until then it is a recommendation, not a finding.

### F18. In physically simulated flows of moderate strength no design fails
- **F, ANUGA ensembles.**
  - Three scenarios: section-mean current 0.40 / 0.50 U downbound and 0.30 U upbound, about 1.55 times that
    in the spans.
  - Each has a forecast and 12 members that perturb discharge, inflow skew, roughness and the river bed.
  - 4,104 runs of 12 navigators gave one failure (FUS-RCP@v2), and V1 had none.
  - The pooled 5 % clearance runs from 0.8 m (V1) to 5.3 m (RCP@v2), but its order varies by scenario:
    upbound, RCP has the smallest margin (5.8 m against 7.4–10.6 m).
- **Fitted errors:** scale sd 10–16 %; a rotation of 1.5–2.3° varying over 100–125 m with no global part.
  The gate fails in every scenario (between-bridge length < 3 x local), so no mid-scale claim is made.
- **Reading (post hoc).** The physically generated forecast errors lack the reach-wide rotation found in
  the real survey pairs, and the passages stay far from the limit. This is consistent with F1.
- **Status: established, descriptive.** The benchmark does not discriminate between designs. It is reported
  as a moderate-flow check: in such flows the choice of design matters little.
- **What it is not:** a test of RCP's lead without a model-drawn truth. That test is the real-error one (F12).


## Analysis of the method (A, 2026-12-18)
*Analytic: the linear-Gaussian closed loop on RCP's plans, 20 feasible GMS scenes (benchmark, envelope and
width sweeps). Script `experiments/v2/method_theory.py`; tables in `manuscript/evidence/method_theory_gms.md` (copy of `results/v2_local/theory/gms_summary.md`);
statements and proofs in `notes/v2_method_theory.md` and `paper/sections/05_method.tex` (Propositions 3–4,
Appendix C). Tanker scenes pending (W2).*

### F19. RCP's gain over same-information designs is allocation, and it grows with the current
- **Equivalence.** RCP's policy equals the H2 policy weighted by its KKT multipliers, to a relative
  difference of 7.3e-4 or less in all 20 scenes. The structure result itself is Hsieh, Skelton & Damra
  (1989) for a quantile objective; it is not claimed as new.
- **The weights:**
  - 1–10 of 1,376 clearance points;
  - the rudder reserve in 56–71 of 84–98 intervals at ≥ 0.4 U, mostly on the approach and between the
    bridges;
  - reserve multipliers up to 11 times the clearance multipliers.
- **Designer weightings fall short.** Oracle-tuned designer H2 weightings (1 or 3 parameters, on all or
  binding items, within the reserve):

  | current | shortfall vs RCP |
  |---|---|
  | still water | 0.2–0.3 m |
  | −0.3 and +0.4 U | 0.6–1.6 m |
  | 0.8–0.95 U | 2.0–2.7 m |

  LQG falls 0.9–4.1 m short and violates the reserve from 0.5 U upward.
- **Status: established (analytic).** It explains F3 and F4: LQG and CC-LQG have the same anticipation and
  a different allocation.

### F20. With the measured current, RCP reaches its information bound; the rudder reserve is the only gap
- **Budget.** m*(z_d) ≤ m*(no reserve) ≤ B^c ≤ B (Proposition 4; the identities are known: Kailath 1968;
  Harris 1989; Madansky 1960). In all 20 scenes:
  - timing gap ≤ 0.04 m;
  - structure gap 0.00;
  - reserve cost 0 in still water, 0.3–0.4 m at 0.4 U, 1.2–1.5 m at 0.8–0.95 U.
- **Simulation agrees.** RCP's failures start at the reserve-limited envelope edge: 16 of 59 failures at
  0.85–0.95 U occur with the rudder at its stop.
- **Status: established (analytic, linear model).** It bounds what any reallocation of the reserve could
  gain (Pilipovsky & Tsiotras 2021 type).

### F21. The measured current is not more informative than the drift; it is model-free and timely, and the two are complementary
- **The drift history's bounds depend on model error.**
  - Without a model-error floor, its bound exceeds the measured current's in all 20 scenes (by 0.1–0.4 m),
    and it loses 0.2–0.5 m to timing.
  - With the floor that stable history designs need in the nonlinear simulation, it loses 0.3–1.1 m to
    timing and falls below the measured current.
  - The crossover is at a floor of ×0.4–0.7 in currents, i.e. about 0.2–0.35 m and 0.2–0.35°.
  - The simulation tuning record: floor 0 gave 16/120 failures, floor 3 gave 5/120.
- **The history's timing loss is non-monotonic in the error's correlation length.** It peaks at
  100–200 m (field) or for between-bridge rotations of 100–200 m, and is small for a global rotation.
- **Nonlinear simulation, same plan** (RCP vs HIST-RCP):
  - similar 5 % clearance under model-consistent errors (median difference 0.21 m over 24 scenes; RCP
    ahead in 15/24; predicted vs simulated differences correlate at only 0.22);
  - RCP clearly better at the 1 % envelope (0.81 vs 0.65 U), on real errors (22 vs 100) and under a
    between-bridge truth (13 vs 24);
  - the history clearly better under log misalignment (F7, F15).
- **Status: established, as model dependence and complementarity.** "Same information, different timing" is
  refuted as a general statement (below).

---

### F22. The theory holds for the tanker; the reserve costs it more
- **Source:** `manuscript/evidence/method_theory_kvlcc2.md` (12 benchmark scenes, `--no-tune`, local run
  2026-12-18, 3 workers, about 80 min).
- SOCP vs weighted-H2 policy: relative difference ≤ 6.9e-4 in every scene (allocation identity).
- Measured current: timing gap ≤ 0.01 m, structure gap 0.00, actuation gap (reserve) 0.00–2.04 m
  (0.6–0.7 m at 0.4 U, 1.35–2.04 m at 0.8 U), larger than the GMS's (≤ 1.49 m).
- Reserve multipliers sum to up to 16.3 with Σλ = 1 (GMS: 7.3).
- Drift history with the HFB allowance: timing gap 0.29–0.98 m. Crossover of the causal bounds at ×0.55–1.29
  of the allowance unit in currents (0.28–0.65 m, 0.28–0.65°), ×1.35–2.32 in still water.
- LQG on the same plan and information falls 0.8–5.1 m short and violates the reserve in 8 of the 9 current
  scenes.
- Deployed vs re-solved policy: the SCP's deployed risk-calibrated clearance lies 0.00–0.57 m below m*(z_d)
  (GMS 0.02–0.37 m); `tab:budget` notes this.
- Designer weightings were not evaluated for the tanker (the oracle took about 40 min per scene).
- **Status: established** (closed form). It completes the pending tanker check of F19–F21.

## Corrections after the independent review (2026-12-18)
- **Envelope (F13).** The 1 % envelope is not resolved by 100 runs per point: Jeffreys-posterior intervals
  reach 0.5 U for every navigator (`manuscript/evidence/envelope_ci.md`). The established claim is the 5 %
  envelope: RCP 0.83 U [0.81, 0.85] vs LQG 0.64, CC-LQG 0.67, RH-CE 0.71, HFB 0.71 (P(RCP higher) ≥ 0.97 each);
  HIST-RCP 0.82 and FUS-RCP 0.84 are not separated from RCP. Closed form at 5 %: within 0.03 U except
  HIST-RCP (0.77 predicted, conservative).
- **Go/no-go (F16).** Only the no-go direction holds: a negative perfect-information bound excludes the
  passage, but a positive bound coexists with 19 % failures at 3.5 B (RCP's own m* there is −0.35 m).
- **Measured errors (F12, F14, F17).** Configuration-level tests (`paper_tables.md`): RCP better than LQG,
  CC-LQG, HFB, POL0 (106 failures) and HIST-RCP under the acceptance rule; not established against FUS-RCP
  (9:5, p = 0.42) or POL (6:5). With the between-bridge design model, CC-LQG 107→32 and HIST-RCP 100→58 while
  RCP 22→34: RCP and CC-LQG then tie. RCP's lead on measured errors depends on its coherent design model.
- **Log tiers (F15).** The vulnerability is sign-dependent: +2 %/+1° gives RCP 65/300 (= V1), −2 %/−1° gives
  10/300. Under +2 %/+1°: HFB 31/300, RH-CE 2/75, LQG 70, CC-LQG 64.
- **Allocation (F19).** Reserve multipliers sum to at most 7.3 with Σλ = 1 (the "eleven times" used Σu^δ/Σu).
  LQG violates the reserve from 0.5 U on in the D = 3L sweep only.

## Refuted (kept with their evidence)
- *"With the discharge known, real survey errors cause no failures"* (local V2 validation): **refuted**. V1 fails
  25 % (real geometry) and 15 % (tight) with the discharge known.
- *"Drift-history feedback is worse and fragile"*: **refuted.**
  - HFB ≈ LQG in V2.
  - On RCP's plan, history alone fails 1/100 at D3 +0.8 (L3).
  - It is the most robust source under log bias.
- *"Joint optimisation adds margin in general"*: **refuted.** RCP ≈ POL wherever V1's plan is well-conditioned.
  Its value is compatibility (F5).
- *"RCP 0 failures in 150 runs"* (local): became 5 in 2,300 at full scale (V2).
- *"Bias-aware fusion removes the log vulnerability without loss"* (F7, local): **refuted in its general
  form** (S). It holds for errors drawn from the model. With real survey errors FUS-RCP fails 47 runs, against
  RCP's 22, and its risk is under-predicted 23-fold.
- *"A ship needs only its drift, not a perfect log"* (F8, implication): **refuted as a practical
  statement** (S). It is true of the model bound. In real flows, drift-history designs fail at the second
  bridge (F14).
- *"A between-bridge term in the error model rescues the history and fused designs on real errors"*
  (pre-registered expectation of M1/M2): **not supported** (F).
  - HIST-RCP: 100 → 58 failures, p = 0.078. FUS-RCP: 47 → 58.
  - Under a synthetic between-bridge truth, the right model does not restore HIST-RCP (24 → 18, p = 0.26).
- *"The between-bridge model costs little if the error is in fact a global rotation"* (M2 expectation):
  **refuted** (F). RCP 0 → 7 failures (p = 0.016), HIST-RCP 1 → 16, LQG 17 → 29.
- *"RCP's lead holds in physically simulated flows"* (H1 expectation): **untestable** there, because no
  design fails (F18).
- *"The drift history has the same information as the measured current and differs only in timing"* (method
  assessment, morning of 2026-12-18): **refuted as stated** (F21). With exact purification the history has
  more information; its shortfall comes from model error, which also delays it.
- *"The history's timing gap grows as the error's correlation length shrinks relative to a reveal distance"*
  (ℓ/d law): **refuted** (F21). The dependence is non-monotonic, peaking at 100–200 m.
- *"The timing decomposition is new theory"*: **not new** (Kailath's innovations identity; Harris's
  minimum-variance dead-time bound; the perfect-information relaxation). Our contribution is the
  field-valued instance and its consequences (F19–F21).
