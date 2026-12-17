# Findings

Each finding: statement, evidence (numbers and source), status, and what would change it. Sources:
V2 = server results `9ce131d` (analysis `notes/v2_results_analysis.md`); L1–L4 = local studies of this phase
(`experiments.md` section B). "Feasible scenes" = the 23 benchmark scenes with a positive-clearance nominal plan.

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
- **Status: provisional (5 scenes, local)**; E1 tests all 24 scenes.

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
- **Status: provisional** (local, GMS only; E1/E2 cover all 24 scenes, the 11 truths and the tanker). The
  fused feedback is designed on RCP's frozen plan; joint design for the fused set (D1) appears unnecessary,
  since it matches or beats RCP in every scene.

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
- **Status: provisional** (model-based).
- **Implication.** A ship does not need a perfect speed log. It needs a model of its log's errors and its own
  drift over ground.

## Prediction and its limits

### F9. The closed-form risk is trustworthy where the closed loop stays near the plan
- **V2, feasible scenes, observed / predicted failures:**
  - LQG 27 / 25.6; tracker-only and plan designs 1.07–1.18; HFB, V1-STIFF, V1-LQI about 1.5.
  - POL on looping upbound plans: 61 / 3.7.
  - RCP: 5 / 2.2 (the excess is saturation on the tanker).
- **Semireal:** real cross-regime survey errors are under-predicted 2–4×.
- **L1** extends the model's validity to sensor-bias questions (F6).
- **Status: established.**

### F10. Actuator use is the price, and saturation the failure mode, of risk-optimal designs
- **V2.**
  - RCP and POL0 spend 18–24 % of the passage above 20° of rudder; LQG spends 8 %.
  - All five of RCP's feasible-scene failures are saturation events on the tanker; LQG passed those seeds.
  - Rudder use alone does not explain the gain: V1-STIFF uses as much rudder and fails 5.4 % of runs.
- **Status: established.** Not addressed yet.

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
- **Status: provisional (model).** E3 verifies it in simulation.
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
- **Status: established.**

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
