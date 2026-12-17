# Findings

Each finding: statement, evidence (numbers and source), status, and what would change it. Sources:
- V2: server results `9ce131d` (analysis `notes/v2_results_analysis.md`).
- S: server results of the additions, `56f8fcc` (analysis `notes/v2_info_results_analysis.md`; tables from
  `info_summary/info_report.md` and `experiments/v2/analyse_info_results.py`).
- L1–L4: local studies of the earlier phase (`experiments.md` section B).

"Feasible scenes" = the 23 benchmark scenes with a positive-clearance nominal plan.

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
- **Status: established for errors consistent with the model. Not supported under real survey errors.**
  The claim "without loss" must be restricted. What would change it: a fused design built on an error model
  with a between-bridge scale, which then matches RCP on real errors (next step 1 in the analysis note).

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
- **Status: established.**
  - Under real errors the closed form is a ranking tool, not a calibrated risk.
  - The paper must state this, and a better-structured error model is the remedy (F14).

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

- **Status: established for RCP**, the only design whose advantage clearly transfers to real errors. Not
  established for the fused and history designs (F14).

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

---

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
