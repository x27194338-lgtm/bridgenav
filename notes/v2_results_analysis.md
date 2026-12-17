# V2 results: independent analysis

Results: commit `9ce131d` on `research/v2` (pushed from the server), produced by code `8ab2c69`.
Analysis: 2026-12-17. Every number below is printed by
`python experiments/v2/analyse_v2_results.py --root <results>/v2` (reads raw `results.jsonl` only; no simulation),
or is taken from the server's `rcp_summary` (macros, figures), which I re-generated locally.

"Feasible scenes" are the 23 benchmark scenes in which at least one nominal planner (V1 or RCP0) finds a passage with
positive clearance. The flag is computed by the aggregator before any comparison and does not use RCP's results;
the one flagged scene (GMS, D = 2L, Uc/U = +0.8) is reported separately, not dropped.

---

## 1. Integrity of the results

- **Complete.** 3,971 of 3,971 cases pass `check_complete.py`. The 23 no-plan cases are counted as failures of every
  run: 15 at St. Louis (V1, LQG, POL; 2024 survey upbound) and 8 in the semireal set (V1, LQG, HFB, POL; one
  real-geometry configuration, 2020→2024 upbound at n0 = +90 m).
- **Reproducible.** Re-aggregating the raw records locally gives every summary table byte-identical and every CSV equal to
  machine precision (largest relative difference 5e-16).
- **The 48 reused robustness cases are valid.** The server copied V1 and HFB runs under the two current-sensor-noise
  truths from the benchmark. Monte Carlo seeds depend only on the scene (`crc32(scene_key|k)`), neither navigator reads
  the current sensor, and the planner's assumed sensor noise is pinned (`plan_sensor_sd: 0.07`), so re-simulation would
  give the same runs. The copied runs are identical to their sources and flagged `reused_from`.
- **Deterministic.** Twelve cases that the diagnosis and benchmark groups simulated independently gave bit-identical runs.
- **Solver status (disclose in the paper).** HFB's policy design was *infeasible* in GMS D3 upbound, in the benchmark and
  under all 11 robustness truths. In that scene HFB falls back to V1's tracker by design, so its rows there equal V1's,
  which accounts for 14 of HFB's 37 feasible-scene failures. The SOCP returned `optimal_inaccurate` for HFB in 28 and
  for POL in 12 of 96 benchmark cases; those solutions were used as returned.
- The NaNs in the commit are benign: a correlation length that cannot be estimated from two survey pairs (not used by
  the planner), and predicted-risk columns for ILOS, which has no risk model.

## 2. Headline results

| | V1 | RCP0 | HFB | POL | LQG | POL0 | **RCP** |
|---|---|---|---|---|---|---|---|
| failures, 23 feasible scenes (of 2300) | 193 | 152 | 37 | 61 | 27 | 16 | **5** |
| failure % (Wilson 95 % CI) | 8.4 (7.3–9.6) | 6.6 | 1.6 | 2.7 | 1.2 (0.8–1.7) | 0.7 (0.4–1.1) | **0.22 (0.09–0.51)** |
| GMS (11 scenes) / KVLCC2 (12 scenes) | 167 / 26 | 127 / 25 | 35 / 2 | 59 / 2 | 26 / 1 | 15 / 1 | **0 / 5** |
| q01 / q05 of min. clearance (m) | 0 / 0 | 0 / 0 | 0 / 2.9 | 0 / 3.2 | 0 / 3.2 | 0.8 / 4.1 | **2.0 / 4.4** |
| mean max rudder (deg); time > 20° (%) | 22.4; 7 | 27.4; 23 | 24.0; 9 | 26.4; 11 | 23.2; 8 | 30.1; 24 | 29.6; 18 |

1. In feasible scenes RCP has the fewest failures. The paired runs give 27:5 against LQG (exact McNemar p = 1e-4),
   15:4 against POL0 (p = 0.02) and 60:4 against POL. Pooled over all 24 scenes, the table in the server summary shows
   RCP and POL0 tied (15:15), because in the infeasible scene every navigator fails (RCP 100 %, POL0 89 %).
2. **The evidence is concentrated.** 16 of the 27 runs that only LQG fails, and all 15 that only POL0 fails, are in one
   scene, GMS D3 +0.8. Without it, RCP vs LQG is 11:5 (p = 0.21) and RCP vs POL0 is 0:4. A scene-level bootstrap of the
   LQG − RCP failure difference gives 22, 95 % CI [−3, 60]. Thirteen of the 23 feasible scenes have zero failures for all
   five current-feedback navigators, so they cannot discriminate between them.
3. **The tail margin, a continuous measure, generalises across scenes.** RCP's 5 % clearance quantile exceeds LQG's in
   21 of 23 feasible scenes (sign test p = 7e-5; median +1.7 m) and HFB's in 18 of 22 (p = 0.004). It does not
   significantly exceed POL's (14:9) or POL0's (12:6, median +0.1 m).
4. **In the hardest feasible scene** (GMS D3 +0.8), RCP fails in 6 of 300 runs across the risk levels z = 1, 2, 3
   (0 of 100 at z = 2). The other navigators: LQG 16/100, POL0 15/100, HFB 12/100, POL 4/100, V1 48/100. Re-planning
   with an estimated current (RH-CE) fails 6 of 25 runs there.
5. **On the tanker RCP is not better than LQG** (1:5, p = 0.22). Its five failures are rudder-saturation events in
   scenes with 14–43 m nominal margins; in two of the three scenes V1 never failed (Section 3.5).
6. **Real survey errors (semireal) preserve the ranking, with little statistical power.** Mean failure % over
   48 configurations:

   | variant | V1 | LQG | HFB | POL | POL0 | **RCP** |
   |---|---|---|---|---|---|---|
   | real geometry, known discharge | 24.8 | 7.7 | 8.3 | 2.3 | 8.1 | **0.4** |
   | real geometry, uncertain discharge | 26.7 | 7.1 | 10.4 | 4.2 | 11.9 | **4.2** |
   | tight geometry, known discharge | 14.6 | 3.8 | 3.3 | 0.0 | 2.1 | **0.0** |
   | tight geometry, uncertain discharge | 15.4 | 2.5 | 2.1 | 0.0 | 0.0 | **0.0** |

   Configuration-level sign tests are significant only against POL0 (11:2) and HFB (10:2), with uncertain discharge in
   the real geometry. Against LQG the per-variant counts are 4:1, 5:4, 2:0 and 4:0 (15:5 pooled, p = 0.04, though the
   units are not independent across variants). POL equals RCP here. Its 2.3 % in the real geometry with known
   discharge comes almost entirely from the one configuration in which the V1 planner found no plan.
7. **The St. Louis bridges do not discriminate between navigators.** No run of any navigator touched a bridge. The 5 %
   clearance at the measured bridges is 47–65 m. Apart from 20 groundings of CCP in the 2016 upbound scene, the only
   failures are in the 2024 high-water upbound scene: V1's planner
   found no feasible plan after 35 min of CPU, and 12–16 % of the runs of every other navigator reached the 6,000 s time
   limit without finishing (median passage 4,210 s for 3.4 km). This is a propulsion limit, not a clearance problem.

## 3. Mechanisms

### 3.1 Why nominal plans fail
The diagnosis runs V1 (nominal plan plus tracking controller) on GMS D3 with one error component at a time. Failures out
of 100 runs, by current:

| component | upbound −0.3 | +0.4 | +0.8 | predicted at +0.8 |
|---|---|---|---|---|
| speed scale 10 % | 2 | 0 | 6 | 8.6 % |
| direction 2.3° | 0 | 1 | **34** | 39.6 % |
| field (8.2 / 4.1 %, ℓ = 28 m) | 0 | 0 | 7 | 7.1 % |
| all | **14** | 2 | 48 | 54.8 % |

In the strong following current the drift comes mainly from the error that is the same along the whole reach, above all
the 2.3° rotation of the mean flow (about 0.09 m/s across the track at 2.2 m/s). A tracking controller corrects position
error only after it has appeared, and the lateral offset of the second opening leaves no room for that. Downbound,
contacts occur at the second bridge or at both (V1: 47 at the second, 73 at both, 27 at the first). Upbound, the
components are harmless alone (≤ 2 %) but fail 14 % of runs together, where the model predicts 2.7 %. That is a
nonlinear interaction on the upbound V1 plans, which loop up to 60° off course; all of V1's upbound contacts are at
the first bridge.

### 3.2 What removes the risk
Paired comparisons in feasible scenes isolate one factor at a time. Failures are discordant runs (first navigator only :
second navigator only); q05 is the scene-level median gain over 23 scenes.

| factor (navigators compared) | failures | q05 |
|---|---|---|
| current feedback, H2 design (V1 → LQG) | 174:8, p = 9e-42 | +4.2 m (19:0 scenes) |
| risk objective instead of H2, same V1 plan (LQG → POL): downbound and still water | 22:3, p = 2e-4 | +0.7 m (14:3) |
| same comparison, upbound | **1:54**, p = 3e-15 | — |
| current sensor instead of drift history, risk objective (HFB → POL), downbound and still water | 11:3, p = 0.06 | +0.25 m (12:4) |
| drift history vs current sensor, different objectives (HFB vs LQG) | 37 vs 27 (28:18, p = 0.18) | HFB ≥ LQG (15:7) |
| plan for risk without current feedback (V1 → RCP0) | 50:9 | 0 (9:9) |
| risk-optimal feedback on the RCP0 plan (RCP0 → POL0) | 143:7, p = 4e-34 | — |
| joint design instead of frozen RCP0 plan (POL0 → RCP) | 15:4, p = 0.02 (one scene) | +0.1 m (12:6) |
| joint design instead of V1 plan + policy (POL → RCP), downbound and still water | 5:4, p = 1 | — |

The dominant effect is feedback that **anticipates the coherent part of the current error before the opening**.
The coherent error is visible early, either directly in the measured current or indirectly in the ship's own drift.
Both sources capture most of the benefit. Drift-history feedback (HFB) is statistically indistinguishable from
measured-current feedback (LQG), with a higher 5 % clearance in 15 of 22 scenes (not significant), once the one scene
where its design was infeasible is set aside (23 failures in the other 22 scenes against LQG's 26). The current sensor gives a faster estimate under large
coherent errors: under a 20 % scale error, HFB fails 51 of 300 runs and LQG 19. Under a 5° direction error, HFB fails 45
and LQG 33.

The objective of the feedback is the second factor: designing for the clearance quantile beats designing for the mean
squared tracking error, provided the plan leaves the linear design valid. The plan for risk without current feedback
(RCP0) barely helps.

### 3.3 How risk-optimal feedback works
The anatomy figure (GMS D3 +0.4) shows the mechanism. H2 feedback keeps the lateral spread uniform (about 1.8 m
everywhere). The risk-optimal feedback lets it grow to about 3.5 m where nothing is at stake and squeezes it to 1.0 m
and 1.3 m at the two openings. Its rudder gain on the measured cross-current changes sign before the second bridge,
first allowing the drift and then cancelling it. Predicted 5 % margins: V1 −0.0 m, LQG 4.9 m, RCP 8.3 m. The prescient
bound, which no linear feedback on these measurements can exceed even if it knew them all in advance, is 8.8 m. Across the benchmark the gap between
RCP and that bound is 0.5 m median (2.4 m maximum). Under this measurement model, little remains to be gained by better
control; further margin needs better information.

The price is rudder activity. The risk-calibrated plans themselves steer harder: in still water the noise-free RCP passage needs
25–30° of rudder, against 8–13° for V1 on GMS and 15–22° on KVLCC2. RCP and POL0 spend 18–24 % of the passage
above 20° (LQG 8 %).
Rudder activity alone does not explain the gain: V1-STIFF uses as much rudder (28.5° mean maximum, 17 % above 20°) and
fails 5.4 % of runs.

### 3.4 What joint design adds
Joint design does not add margin in typical scenes; its value is that **plan and feedback stay compatible**. Each
two-step design fails in a different class of scenes:
- POL (V1 plan + risk policy) breaks down upbound, where V1 plans loop. The model predicts ~0 failures, and the
  simulation gives 16 % and 38 % (55 upbound failures, 48 of them groundings).
- POL0 (frozen RCP0 plan + risk policy) is mis-allocated in the strong following current: that plan is shaped for the
  open-loop dispersion, not the closed-loop one. It fails 15 % of runs where RCP fails 0–4 %.

RCP does not fail in either class. According to its own model, the joint optimisation gives up nominal clearance (on
average 1.5 m; in GMS D3 +0.8 from 6.6 m to 3.8 m) to gain risk margin (on average +1.4 m; −0.5 → +1.7 m in that scene)
in 23 of 24 scenes. This is in-sample, the quantity the optimiser maximises. The simulated counterpart is POL0's
15/100 against RCP's 0/100, and its model predicted 12.8 % against 2.0 %.

### 3.5 How RCP fails
1. **Infeasible geometry.** When no plan clears the piers, maximising the worst per-pier quantile does not minimise the
   failure probability (RCP 100 %, POL0 89 %). The model flags this before sailing: every navigator's predicted contact
   probability is ≥ 0.9 there and ≤ 0.02 for RCP in every feasible scene. That makes it a go/no-go indicator.
2. **Rudder saturation on the tanker.** All five feasible-scene failures of RCP are KVLCC2 runs in which the rudder hit
   35° and stayed above 20° for 51–74 % of the passage. LQG passed all five seeds (clearance 1.5–40 m). Clearance falls steadily
   with rudder demand (median 37 m when the rudder is above 20° for under 10 % of the time, 28 m at 50–60 %), so this is a
   tail of saturation, not a separate mode. POL0 has more heavily saturated runs (152 against RCP's 60 with more than
   40 % of the time above 20°) but only one failure. The joint plan sits closer to the piers and relies on the feedback,
   which saturation removes. The linear model has only a per-interval rudder reserve (z_δ = 3) and does not see this.
3. **Speed-log bias.** The measured current is GNSS velocity minus the log, so a 2 % scale error and 1° misalignment add a
   constant error of the same size as the 2.3° flow-direction error the feedback is meant to cancel. In the strong
   following current RCP then fails 65 % (V1 50 %, LQG 38 %, POL 43 %, HFB 18 %). Upbound, LQG fails 32 % and RCP 0 %.
   This is the only robustness truth in which RCP is not the best navigator, and the most serious practical weakness.
4. **Unmodelled field structure.** With field amplitude doubled, every navigator degrades at +0.8 (RCP 36 %, LQG 57 %,
   HFB 61 %, V1 65 %). The same happens with a band-limited field of 200–600 m wavelength (RCP 30 %, LQG 44 %). RCP
   remains best, but absolute risk is far above its prediction.

Under the other mis-specifications RCP stays best and nearly unaffected: half amplitude, half or double correlation
length, 20 % scale error, 5° direction error, current-measurement noise of 0.15 or 0.30 m/s, and a rudder 20 % weaker.
Its largest failure count in these truths is 9 of 300, against 2–33 for LQG. RCP vs LQG is significant in 9 of the
11 truths (not with half amplitude, 2:0, or with log bias, 35:30).

## 4. Real current errors (semireal and St. Louis)

- **The real pattern mismatch matters even when the discharge is known.** That runs against what I reported after the
  local runs. With the discharge known, the only error is the real change of the flow field between two surveys at the
  same mean speed. V1 still fails 25 % of runs in the real geometry and 15 % in the tight one, and LQG 7.7 % and 3.8 %.
  Making the discharge uncertain adds little for most navigators (V1 24.8 → 26.7 %, LQG 7.7 → 7.1 %). It matters most for
  RCP in the real geometry (0.4 → 4.2 %).
- **Failures follow the flow regimes.** They concentrate wherever the August 2020 low-flow survey is the prior for a May
  high-flow truth (2020→2016, 2020→2024), plus 2016→2024. Planning in 2016 or 2024 and sailing in 2020 is benign.
- **Absolute risk is under-predicted with real errors.** The leave-one-survey-out error model ranks the navigators
  correctly but predicts 2–4 times too few failures. Examples: LQG with truth 2016, real geometry, 2.6 % predicted
  against 11.9 % observed; RCP with truth 2024 and uncertain discharge, 4.0 % against 11.2 %. Three surveys from two flow
  regimes cannot calibrate a stationary error model.
- **St. Louis serves as a feasibility demonstration on real geometry, not as a comparison.** No contacts occurred, the
  clearance margins are tens of metres, and the binding constraint in high water is headway, not drift. Both survey-swap
  tests produced zero failures for every navigator.

## 5. How far the closed-form risk can be trusted

| setting | observed / predicted failures |
|---|---|
| LQG, feasible scenes | 27 / 25.6 (1.05) |
| RCP0, CCP, POL0, V1 | 1.07, 1.08, 1.18, 1.17 |
| HFB, V1-STIFF, V1-LQI | 1.47, 1.51, 1.55 |
| RCP | 5 / 2.2 (saturation failures on the tanker, Section 3.5) |
| POL, upbound loop plans | 61 / 3.7 (16.7) |
| semireal (real survey errors) | 2–4 times under-predicted |

Scene by scene, the mean absolute error is 1.3 percentage points and the mean bias is +0.9 points for tracking alone and
+0.6 points for the optimised feedbacks (the model is slightly optimistic). The predicted 5 % clearance quantiles lie on
the diagonal except for POL and HFB on the upbound loop plans. Summary: the model is trustworthy wherever the closed loop
stays near the plan and the rudder unsaturated, under the synthetic error model. It is not trustworthy for real
cross-regime mismatch.

## 6. Critical evaluation

**Importance: moderate, and real within a clear niche.** Current-induced pier contact matters where openings are
narrow relative to the ship and currents are strong. Examples are older multi-span bridges on inland waterways at high
water, and large vessels at bridges designed for smaller ones. The St. Louis results show that wide modern spans are not
this case. The mechanism (Section 3.1) and the remedy (Section 3.2) carry an operational lesson that does not depend on
RCP: anticipate the reach-scale error before the opening, from the measured current or the drift. The failure rates in
the benchmark (≥ 1 % for good navigators) are far above acceptable real-world risk; the scenes are stress tests. The
paper should therefore argue in terms of margin at a stated risk level (q01, q05), not absolute failure rates.

**Novelty: narrower than a method paper and defensible as an engineering contribution.** The machinery is established:
disturbance-feedback SOCP, SCP and covariance steering through random fields (Ridderhof & Tsiotras 2022). What is new:
- the information pattern (feedback on a noisy measurement of the disturbance itself);
- the per-pier quantile risk over a sequence of openings, with the innovation decomposition and prescient bound;
- error statistics calibrated from repeated ADCP surveys;
- a controlled decomposition of the failure mechanism and of the remedies, on validated ship models and with
  independent competitors (LQG, RH-CE, HFB).

**Solidity: strong pipeline, concentrated evidence.**
- Strengths: complete, bit-reproducible results; paired seeds; flags defined before any comparison; independent
  competitors with the same information; prediction tested against simulation; 11 mis-specified truths; real survey
  errors.
- Weaknesses: the failure-count superiority rests largely on one scene class (the inland ship in a strong following
  current); the semireal benchmark has little statistical power; there is no real narrow-opening test; a realistic sensor effect (log bias) reverses the
  ranking, and actuator saturation causes RCP's only failures in feasible scenes.

## 7. The strongest defensible contribution (proposed framing)

> Passages through consecutive bridge openings fail mainly because of the part of the current error that is coherent
> over the reach. Tracking cannot anticipate it, and a closed-form linear dispersion model predicts the resulting risk
> before the passage. Feedback that estimates the coherent error early, from the measured current or the ship's drift,
> removes most of the risk. Designing that feedback for the per-pier clearance quantile, jointly with the plan, is a
> convex problem. It concentrates the ship's precision at the openings, raises the 5 % clearance margin over an
> H2-optimal design in 21 of 23 scenes (median 1.7 m), eliminates failures in the hardest feasible inland scene, and
> stays best under 10 of 11 model mis-specifications and with real survey errors. Joint design is what keeps the
> risk-optimal feedback valid across scenes.

**Claims to drop:** "RCP is better everywhere", "joint optimisation adds margin in general", "the current sensor is
indispensable", and "the predicted risk is calibrated for real errors".

**Claims in the current manuscript contradicted or qualified by the full results:**

| location | current claim | status |
|---|---|---|
| 08 Practical use | with the discharge known, the real change of the flow pattern "rarely made a passage fail", so a discharge estimate is "worth as much as" a flow prediction | **contradicted**: V1 fails 25 % / 15 % with known discharge; discharge uncertainty adds little except for RCP in the real geometry |
| 08 Discussion | the drift history is "a poorer substitute" whose gains "amplify the discrepancy" | **contradicted in part**: HFB ≈ LQG and is the most robust navigator to log bias; it is weaker under large coherent errors and was infeasible in one scene |
| 08 Practical use | the Doppler log "measures the current at the ship" | **qualify**: 1° misalignment reverses the benefit (Section 3.5) |
| 07 Results | paired table pooled over all 24 scenes | **qualify**: primary comparison in feasible scenes; report the concentration and the scene-level q05 tests |
| 08 Limitations | the model is "optimistic where the steering gear saturates" | **confirmed**, and saturation is RCP's own failure mode on the tanker |
| abstract and highlights | "current feedback gives most of the gain; risk-optimal feedback needs its own plan" | **confirmed**, sharpened by Section 3.2 |
| 08 Practical use | the closed-form model could support go/no-go decisions | **confirmed in the synthetic benchmark; not with real errors** (2–4× under-prediction) |

Earlier conclusions from the local validation runs that the full results overturn:
- RCP's "0 failures in 150 runs" became 5 in 2,300 at full scale.
- Track-history feedback is not "worse and fragile"; it matches LQG.
- With the discharge known, real survey errors do cause failures.

## 8. Remaining weaknesses, by severity

1. **Sensitivity to speed-log bias.** This is a deployment issue for any measured-current feedback and the worst for
   RCP. A reviewer will find it in our own robustness figure.
2. **Concentrated evidence.** Most feasible scenes are non-discriminative. The failure-rate advantage over LQG and POL0
   rests on one or two scenes; the scene-level q05 gain over LQG is broad but modest (1.7 m).
3. **Actuator use and saturation.** The risk-calibrated plans and feedbacks spend two to three times as long above 20° of
   rudder as LQG.
   Saturation causes RCP's tanker failures and is not in the model.
4. **No real narrow-opening validation.** St. Louis is non-discriminative. The semireal geometry is synthetic, and with
   real cross-regime mismatch absolute risk is under-predicted 2–4×.
5. **Fragile components of the baselines.** The V1 planner fails in two real configurations and its upbound plans loop.
   HFB's design is infeasible in one scene. These are honest outcomes but invite "strawman" objections; the loop plans
   in particular inflate POL's failures.
6. **Unmodelled physics.** Pier wakes and recirculation, bank and shallow-water effects, and wind; the error field is
   stationary.
7. **Computation.** RCP design takes 79 s median (387 s maximum; 260–300 s for the St. Louis reach), which is fine before
   a passage. Re-planning online with RH-CE costs about 2 min of CPU per passage and performed no better than LQG.

## 9. The most valuable direction for further research

**Primary: make the information channel robust by fusing the measured current with the drift history, in a design
that knows about the speed-log bias.**

Why this direction:
- The central mechanism is anticipation of the coherent error.
- The two information sources have complementary failure modes. The measured current is fast but inherits the log's
  scale and misalignment bias. The drift history is slower and model-based but immune to log bias.
- The data show both halves. Under a 2 % / 1° log bias the measured-current navigators collapse (RCP 65 %, worse than
  no feedback), while HFB stays at 18 %. Under large coherent errors (scale 20 %, direction 5°) the current sensor beats
  the drift history.
- The existing general-measurement SOCP (`optimize_policy_meas`) can take both measurements. The log bias becomes an
  uncertain constant in the measurement model; the drift history makes it observable during the passage, and the
  optimiser weighs the sources by their error models. The innovation decomposition then quantifies the margin lost to
  sensor bias, a clean and new result.

This removes the main practical objection, stays training-free and within the RCP framework, and can be tested on
existing truths (log_bias, scale_20, dir_5) against existing baselines (LQG, HFB, RCP).

**Secondary:**
1. *A passage-level actuator budget.* Constrain the probability of rudder saturation over the whole passage, or
   penalise plan rudder and feedback gain, and verify by sampling. This addresses the tanker failures and the rudder
   activity a reviewer will see.
2. *Evaluation by difficulty, not by grid.* Sweep the opening width or current speed up to the feasibility boundary and
   report margin at a fixed risk level and failure rate against difficulty. This replaces a grid in which 13 of 23
   feasible scenes say nothing, and removes the dependence on one scene.
3. *A real narrow-opening site with repeated surveys,* if one exists, would give the real-data test St. Louis cannot.
   A discharge-conditioned error model (separate statistics per flow regime) would address the 2–4× under-prediction.

None of this has been implemented or run; methodology and experiments are unchanged.
