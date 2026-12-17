# BridgeNav after V2: reassessment in light of three recent papers

Date: 2026-12-17. Inputs: the full V2 results (commit `9ce131d`; analysis in `notes/v2_results_analysis.md`) and three
papers the user supplied, read in full:

- **[Z]** Zuo, Liu, Zhuang, Wan, Shu (2026). *A data-driven approach for determining navigation waters influenced by
  bridges.* Ocean Engineering 352, 124509. Already in `refs.bib` as `zuo2026influence`.
- **[R]** Rose, Aggarwal, Jewison, How (2024). *REVISE: Robust probabilistic motion planning in a Gaussian random
  field.* arXiv 2411.13369, 6 pages (ACC 2025). Already in `refs.bib` as `rose2025revise`.
- **[W]** Wang, Zhu, Wen, Tian (2025). *Parametric dynamic modeling-based robust nonlinear model predictive control
  design for tracking unmanned surface vehicle trajectory.* Ocean Engineering 328, 121074. Not cited yet.

Scope: judgement and recommendations only. No method, code or experiment has been changed.

---

## 1. What each paper does, and what it means for us

### [Z] Traffic behaviour at a real bridge (AIS, Nanjing Yangtze River Bridge)
**What it does.** It uses cargo-ship AIS tracks through three navigable spans: August 2019, plus one month per season.
Trajectories are cleaned, interpolated and clustered (Hausdorff distance, DBSCAN), and a GPR centreline is extracted.
Three profiles are then built along it: a 95 % KDE lane boundary, acceleration, and course difference. The "bridge
area waters" are delimited where these profiles change.

**Main observations:**
- The 95 % lane narrows from about 240 m to about 90 m at the sixth span, and from about 215 m to about 80 m at the
  eighth span. The narrowing starts about 2.4–2.6 km upstream and recovers about 1.1–1.3 km downstream.
- Course corrections concentrate within about 1 km of the bridge, peaking at about 9° just past the span.
- The centreline crosses about 12–13° off the bridge normal, because the bridge sits near a bend.
- Downbound ships slow down and adjust earlier, and recover over a longer distance, than upbound ships.
- Lane width is stable across seasons, while speed and course changes are strongest in May and August, which [Z]
  attributes to hydrological conditions.

The paper is explicitly descriptive. It names current and controllability as drivers but does not model them, and
its limitations are a single bridge and a single ship class.

**Implications for us:**
1. *Significance.* Bridge reaches are a recognised, actively studied safety bottleneck. Regulatory zones are still set
   by experience, and the state of the art for quantifying them is descriptive. Our work answers the question [Z]
   leaves open: why ships must prepare before an opening, and how much margin a given current uncertainty requires.
   The two are complementary: AIS describes, our model explains and designs.
2. *A real-world parallel to the allocation principle.* Real traffic is wide where precision does not matter and tight
   at the span. The risk-optimal feedback produces the same shape in the anatomy scene: lateral spread up to 3.5 m away
   from the openings and 1.0–1.3 m at them. H2-optimal LQG holds a uniform 1.8 m. **Caveat:** the AIS funnel mixes
   route choice across many ships with each ship's control dispersion. It is a parallel and a testable prediction, not
   evidence.
3. *The direction asymmetry matches.* In [Z], downbound ships need earlier preparation and longer recovery. In our
   diagnosis, strong following currents produce most failures (V1: 48 % at +0.8 against 14 % upbound).
4. *Representativeness check.* The Nanjing spans, like the St. Louis spans, are wide relative to the ships: real lanes
   use only a fraction of the span. That matches our St. Louis result, where no navigator touched a bridge. Our
   synthetic openings, four beams wide, represent narrower crossings, and the paper must say so explicitly
   (Section 3).

### [R] REVISE: covariance steering in a Gaussian random field
**What it does.** It extends Ridderhof & Tsiotras (2022) to multi-query belief roadmaps:
- The field is linearised (frozen) around the nominal trajectory.
- Control is **state-history feedback**, because in a random field the disturbance is latent and the Markov property
  fails, so the history reveals it.
- A robust sigma-point edge controller relinearises the field around 4n sigma-point trajectories and minimises the
  worst-case largest eigenvalue of the final covariance.
- Edge rewiring provably improves roadmap coverage.

Evaluation uses Wasserstein distance between planned and simulated final distributions, on a triple-integrator
"quadrotor" in a synthetic wind field.

**Implications for us:**
1. *Our HFB baseline is the controller class of this literature.* State-history feedback is what R&T 2022 and REVISE
   use; HFB is that structure with our per-pier risk objective. The paper should say so. It answers the charge that our
   baselines are our own variants: the closest academic method is in the comparison and comes out statistically level
   with LQG (37 against 27 failures, p = 0.18).
2. *The accuracy problem REVISE solves is not ours, and we can show why.* REVISE robustifies against nonlinearity in
   the field when the state distribution is wide compared with the field's variation. In our passages, lateral
   dispersion (1–4.5 m) is small compared with the field's correlation length (28 m). The dominant errors are
   reach-scale (coherent), so linearising the field is accurate. Where our closed-form prediction fails, the vehicle and
   the actuator are to blame: the upbound loop plans (POL: 61 failures observed against 3.7 predicted) and rudder
   saturation (the tanker). This is a precise, testable statement that separates our setting from theirs.
3. *Novelty boundary.* Neither R&T nor REVISE uses a direct, noisy measurement of the disturbance, a per-item risk for
   an extended hull, error statistics calibrated from data, or a validated vehicle model. They also provide no bound
   that separates information-limited from control-limited performance. Our innovation decomposition and prescient bound
   do (Section 5).

### [W] EF-NMPC: the mainstream "estimate and compensate" approach in Ocean Engineering
**What it does.** It identifies a USV model with an EKF, estimates the lumped disturbance with a fixed-time sliding-mode
observer, and tracks with NMPC under hard obstacle and actuator constraints. Disturbances are first-order Markov
processes. Evaluation uses IAE/ITAE on a few deterministic scenarios (multi-obstacle, circular, and a route at the
Yangtze–Han confluence that takes only its geometry from the map). Ten repetitions are used for the observer
comparison, and tuning is by trial and error.

**Implications for us:**
1. *It defines the competitor class a reviewer from this journal will expect: certainty-equivalent control.* The
   disturbance is estimated and compensated as if the estimate were exact. Our RH-CE (NMPC re-planning with an on-board
   GP current estimate) belongs to this class, and so in spirit does integral action (V1-LQI). In V2, RH-CE fails 6 of
   175 runs on the feasible GMS scenes, against 4 for LQG and 0 for RCP. In the hardest scene it fails 6 of 25, and it
   costs about 2 min of CPU per passage. The class is therefore represented and beaten, but **with low power**:
   25 runs per scene, eight GMS scenes.
2. *An objective mismatch we can name.* This literature optimises and reports **mean tracking error** (IAE/ITAE,
   quadratic costs). Bridge safety is a **tail property at specific places**: the clearance kept in the worst few
   percent of passages, at the piers. V2 shows the difference matters even with identical information and plan. On
   well-conditioned plans, risk-optimal feedback beats H2-optimal feedback by 22:3 failures, and RCP's 5 % clearance
   exceeds LQG's in 21 of 23 scenes. This is a central, citable message.
3. *Actuator limits are first-class in this community* ([W] Table 1 lists the constraint handling of 19 recent
   controllers and its own). Our rudder saturation and heavier rudder use (RCP and POL0 spend 18–24 % of the time above 20°, LQG
   8 %) will be noticed.
4. *A motion-based observer is the "drift-history" information source.* Unlike GNSS minus the log, it is immune to
   speed-log bias but depends on the model. That is exactly the trade-off between HFB and LQG/RCP in our robustness
   results, and it points to the fusion opportunity (Section 6.2).
5. *Rigour contrast.* Paired Monte Carlo, thousands of runs, error statistics from real surveys, mis-specified truths
   and completeness checks put our evaluation well above this paper's protocol, but only if we present it as risk
   evaluation, not as one more tracking comparison.

---

## 2. The central scientific insight

> **Pier-contact risk in a bridge passage is an information-and-allocation problem.** The drift that causes contact
> comes from current errors that are coherent over the reach, which a tracking controller sees only after they have
> moved the ship. The remedy has two parts: estimate the coherent error early, from the measured current or from the
> ship's own drift, and spend the corrective authority where the clearance is decided, at the openings. Once both are
> done, the residual risk is set by the quality of the information, not by the controller.

Every link has V2 evidence:

| link | evidence (V2, feasible scenes unless stated) |
|---|---|
| coherent errors dominate | V1 at +0.8, by error component: 2.3° direction error alone 34 %, field alone 7 %, discharge scale alone 6 %, all together 48 %. Scaling argument (already in Section 4 of the paper): coherent drift grows with distance, field-induced drift with its square root, so coherence dominates when the passage is long compared with the correlation length (D ≫ ℓ; here D/ℓ ≈ 11) |
| tracking reacts too late | V1 contacts downbound fall mostly at the second, offset opening (47 there, 73 at both, 27 at the first) |
| anticipation removes most risk | V1 → LQG: 174:8 discordant runs; 5 % clearance +4.2 m (better in 19 scenes, worse in 0) |
| source of information is secondary (nominal sensors) | HFB (drift history) ≈ LQG (measured current): 37 vs 27 failures, p = 0.18; 23 vs 26 outside HFB's one infeasible scene |
| allocation adds tail margin | same plan, same information: risk-optimal vs H2 feedback 22:3 (downbound and still water); RCP's 5 % clearance above LQG's in 21 of 23 scenes (median +1.7 m); spread squeezed to 1.0–1.3 m at the openings |
| plan and feedback must be compatible | each two-step design fails in its own scene class (POL on loop plans upbound: 55 failures; POL0 in the strong following current: 15/100); RCP in neither |
| residual risk is information-limited | RCP is within 0.5 m (median; 2.4 m max) of the prescient bound; a 2 % / 1° log bias raises RCP's failures to 65 % at +0.8 (V1 50 %, HFB 18 %); real cross-regime errors are under-predicted 2–4× |

**Why this is better than "RCP beats the baselines":**
- It is general: it explains every navigator's behaviour, not only RCP's.
- It is robust to the concentration problem. The failure-count lead rests on one scene; the mechanism and the margin
  effects are seen across scenes.
- It turns the weaknesses (log bias, real-error calibration) into consequences of the thesis rather than embarrassments.
- It gives RCP a precise role: the minimal design that realises anticipation and allocation and can *measure* how far it
  is from the information limit.

---

## 3. Significance of the research question: reassessed

**Strong points:**
- Bridge reaches are where regulators act. The USCG closes the St. Louis harbour at high water, and Chinese and US
  rules define bridge control zones whose extent is set by experience ([Z]).
- Autonomous inland vessels need *quantitative* margins.
- No prior work quantifies the error of a current prediction at a bridge reach and its effect on a controlled passage.
  [Z], [W] and the bridge-safety studies in our related work treat the current as given, as a statistical traffic
  pattern, or as a disturbance to compensate.

**The honest limit:** the question bites only where openings are narrow relative to the ship, currents are strong and
the prediction errs. At wide modern spans (St. Louis, Nanjing) current-induced contact risk is negligible. Our results
show this (no contacts at St. Louis), and [Z]'s lane widths imply it.

**Recommendation:** state the regime explicitly and own it.
- Name where it applies: narrow, non-aligned openings (the Seine in Paris is already cited), older multi-span bridges,
  large ships at bridges built for smaller ones, and high water.
- Present St. Louis as the wide-span control case it is.
- The regime needs real examples with documented span widths. *These must be verified before citing; I have not checked
  any beyond those already in `refs.bib`.*

A known mean skew of the flow at the piers (about 12–13° at Nanjing, [Z]; cross-flow, Geng 2023) need not be added to
the benchmark. A *known* skew costs effective width (the B + L sin β term of the code formulas we cite) and is handled
by the plan. The *uncertain* part, the direction error, is already the dominant term of our error model. A width sweep
(Section 6.1) therefore covers it.

---

## 4. Benchmark: representativeness and rigour

**Rigour is a genuine strength**: paired seeds, flags fixed before comparison, completeness checks, results reproducible
bit for bit, independent competitors, 11 mis-specified truths, real survey errors. This is well above [W] (a few
deterministic runs, IAE) and [R] (toy dynamics, synthetic field).

**Three representativeness issues, in order of importance:**
1. **In-model synthetic errors.** In the 24 synthetic scenes the truth's error statistics are the planner's model.
   That is fair *between* model-based designs (RCP, LQG, HFB and POL share the model) but says nothing about
   robustness. The out-of-model evidence is stronger and should carry more weight in the paper: real survey errors in
   tight openings (RCP best or tied in all four variants) and the 11 mis-specified truths (RCP best in 10).
2. **Low discriminative power.** In 13 of 23 feasible scenes none of the five current-feedback navigators fails. The
   failure-count lead over LQG and POL0 rests mainly on GMS D3 +0.8. The grid was not designed around the difficulty
   boundary, which is where designs differ.
3. **Regime and geometry.** The channel is straight, the openings are four beams wide and two bridges are offset by
   half a ship length; there are no pier wakes or bends. This is defensible as a controlled testbed, provided the
   regime claim (Section 3) and the skew argument above are made explicitly.

**Minimal fix:** an *operating-envelope* experiment in the discriminative regime (Section 6.1). Keep the rest of the
benchmark as it is.

---

## 5. Competitiveness of baselines, novelty and potential

### Baselines
The set covers the design space along three axes:
- *Information*: none (V1, V1-STIFF, V1-LQI, ILOS, V1-RH); measured current (LQG, POL, POL0, RH-CE, RCP); drift
  history (HFB).
- *Objective*: tracking or H2 (V1 family, LQG) against risk (HFB, POL, POL0, RCP).
- *Re-planning*: RH-CE and V1-RH.

It contains the textbook disturbance-rejection responses: integral action (V1-LQI, which fails 11 % against V1's 8 %)
and an ILOS guidance law (51 %). It also contains the H2-optimal design for the same information (LQG), the
literature's state-history covariance steering (HFB) and the certainty-equivalent NMPC class (RH-CE). **This is a
competitive set.** Three weak spots need attention:
1. **RH-CE is under-powered** (25 runs × 8 GMS scenes). It is the competitor an Ocean Engineering reviewer will care
   about most. Fix: run it at 100 runs in the operating-envelope scenes.
2. **HFB is presented as our own variant and has a disclosed defect.** Its design was infeasible in GMS D3 upbound,
   where it falls back to V1, and its model-error floor was tuned on four GMS scenes. Fix: present it as the
   state-history controller of R&T and REVISE, report the infeasibility, and show results with and without that scene.
3. **The V1 planner's upbound loop plans inflate POL's and HFB's failures.** LQG survives them. Fix: say so, and base
   the "risk objective" comparison on downbound and still-water scenes, where the plans are well-conditioned (22:3).

**Not needed:** a separate observer-plus-NMPC baseline in the style of [W]. With the model known, such an observer
estimates the same quantity as GNSS minus the log, from the motion. Its information pattern is HFB's, and its control is
RH-CE's certainty equivalence. Argue the coverage in the related work and cite [W] there. A motion-observer variant of
RH-CE is a cheap fallback if a reviewer insists.

### Novelty (defensible) and potential
Defensible novelty, against R&T, REVISE, [W] and the bridge-safety literature:
1. Feedback on a **direct, noisy measurement of the disturbance**, with an innovation decomposition that gives a
   **prescient bound**: no linear feedback on the same measurements can exceed it, even one knowing them in advance.
   This lets us state that the remaining risk is limited by information, not by control. Neither R&T nor REVISE has
   such a bound.
2. A **per-pier quantile risk** for an elongated hull at a sequence of openings, designed as an SOCP (for a fixed
   plan) or by SCP (jointly with the plan), with predicted risk tested against simulation.
3. **Error statistics calibrated from repeated ADCP surveys**, with an honest account of how far they transfer: the
   ranking holds and absolute risk is 2–4× too low across flow regimes.
4. **The mechanism and the decomposition** (Section 2), established with validated hulls and independent competitors.

Do not claim: joint plan–feedback optimisation as such (it is standard in covariance steering; our contribution is
evidence on *when and why* it matters), a new optimisation technique, or calibrated absolute risk for real errors.

Potential uses:
- **Value of information.** The prescient bound prices sensors and forecasts: how much margin would an upstream current
  meter, a better discharge forecast or a calibrated log buy? This use is unique to our formulation.
- **Operating envelopes.** The highest current or discharge at which a given ship can pass a given bridge pair at a
  stated risk. This complements [Z]'s zones and the USCG's high-water closures.
- **Autopilot add-on.** The policy costs two inner products per control step.

---

## 6. Most important weaknesses and the opportunity in each (ranked)

### 6.1 The evidence rests on failure counts in one scene → rebuild it around margins and an operating envelope
- **Analysis only:** make scene-level margins the primary endpoint: the 5 % clearance quantile per scene (21 of 23
  against LQG). Report failure counts as secondary, with their concentration disclosed.
- **One targeted experiment:** sweep difficulty where designs differ. Use GMS, D = 3L, offset 0.5L, and either the
  current downbound (Uc/U ∈ {0.5, …, 0.9}) or the opening width (W/B ∈ {3, 3.5, 4, 5} at +0.8).
  - Navigators: V1, LQG, HFB, RH-CE, POL0, RCP; 100 paired runs each.
  - Report failure probability and clearance quantiles as curves against difficulty.
  - Report the **envelope**, the difficulty at which each navigator's failure rate crosses 1 %, together with the
    model's predicted envelope, which tests the go/no-go claim.
  - Cost: RH-CE dominates, about 25–50 core-h. Everything else is small.
- **Why:** it converts "RCP wins one scene" into "RCP extends the navigable current or width by X at equal risk", an
  operational quantity that ties directly to high-water closures.

### 6.2 The information channel is fragile (speed-log bias) → fuse the measured current with the drift history
- The thesis predicts this weakness, and it is the most serious one in practice. Under a 2 % / 1° log bias, RCP fails
  65 % in the strong current, worse than no current feedback. HFB, which uses only the drift, fails 18 %.
- **Opportunity:** one design that feeds back *both* sources and includes the log's scale and misalignment as uncertain
  constants in the error model.
  - The general-measurement SOCP (`optimize_policy_meas`) and HFB's history machinery already exist.
  - The drift history makes the bias observable during the passage, and the optimiser weighs each source by its error
    model.
  - The prescient bound with both sources measures what the extra information is worth.
- **Test:** existing truths (nominal, log_bias, rudder_080, scale_20, dir_5) against LQG, HFB and RCP.
- **Expected outcome (a hypothesis, not a result):** close to RCP under nominal sensors, and close to HFB or better
  under log bias.
- **Why:** it deepens the central insight, closes the main practical objection and subsumes the observer-based
  information pattern of [W]. It extends the method rather than adding breadth.

### 6.3 Actuator use and saturation → report, then mitigate cheaply
- RCP's five feasible-scene failures are all saturation events on the tanker.
- The risk-calibrated designs spend two to three times as long above 20° of rudder as LQG.
- Rudder use alone does not explain the gain: V1-STIFF uses as much rudder and fails 5.4 %. Show that control in the
  paper.
- Mitigation within the method: a stricter rudder reserve for slow, large ships, or a rudder-use term in the plan,
  checked by sampling the saturation rate over the whole passage. A new controller class is not needed.

### 6.4 Absolute risk with real errors (2–4× under-predicted) → reposition the prediction
- Present the closed-form risk as a design and ranking tool that is calibrated where the closed loop stays near the
  plan, and say explicitly that it under-predicts across flow regimes.
- Regime-conditioned error statistics (separate statistics for low and high flow) are the principled fix but need
  more surveys. Keep it as future work.

### 6.5 Real-world validation is thin → make a falsifiable prediction, and validate later
- St. Louis does not discriminate between navigators, and the semireal tests use real fields in synthetic geometry.
- The theory makes a testable prediction for AIS data: the lateral spread should be narrowest at the openings, and
  more so downbound and at high water. [Z] and Son et al. (2020, already cited) show the data exist.
- Put this in the discussion as a prediction and future validation, not as evidence.

---

## 7. A coherent narrative for the paper

**One-paragraph story (abstract level):**
1. *Observation.* Ships passing consecutive bridge openings plan against a predicted current that errs. Repeated ADCP
   surveys at St. Louis show the error is partly a rotation and rescaling of the whole flow and partly a short-range
   field.
2. *Mechanism.* With validated manoeuvring models, the coherent part causes the failures. Tracking corrects drift only
   after it has appeared, and the offset between openings leaves no time to recover.
3. *Remedy, part one.* Anticipating the coherent error, from the measured current or from the ship's drift, removes most
   of the risk.
4. *Remedy, part two.* Designing the feedback, jointly with the plan, for the clearance kept at the piers with a stated
   probability concentrates precision at the openings. It raises the 5 % clearance margin over H2-optimal feedback in
   21 of 23 scenes, comes within 0.5 m of the bound for any feedback on the same measurements, and stays best under
   real survey errors and 10 of 11 model mis-specifications.
5. *Limit.* What remains is an information problem: a 1° speed-log misalignment can erase the benefit, and real
   cross-regime errors are larger than three surveys suggest. (With 6.2 done, this becomes: fusing the drift history
   restores robustness.)

**Section emphasis changes (no restructuring from scratch):**
- *Introduction.* Lead with the information-and-allocation thesis. Name the regime. Cite [Z] for the empirical funnel
  and the direction asymmetry, and [W] for the certainty-equivalent, mean-error paradigm we depart from.
- *Related work.* Add the observer-plus-MPC line ([W]). State that HFB is the controller class of R&T and REVISE.
  Explain why linearising the field is not our bottleneck, unlike REVISE's.
- *Method.* Promote the prescient bound from a remark to the analysis tool that separates information from control.
- *Results.* Order the findings: mechanism → anticipation → allocation → compatibility → information limit. Make margins
  and (if run) the operating envelope primary, failure counts secondary, and in-model and out-of-model evidence clearly
  separated.
- *Discussion.* Cover the AIS parallel as a prediction, value of information, operating envelopes, and limits.

---

## 8. What I would not do

- Robust sigma-point relinearisation in REVISE's style. Linearising the field is accurate here (dispersion ≪ ℓ).
- An AIS processing pipeline in [Z]'s style. It is valuable but a separate project; keep it as a stated prediction.
- New observer or NMPC controllers in [W]'s style. RH-CE and HFB cover the class; at most add a motion-observer
  variant of RH-CE.
- Wind, traffic, more hulls, learning-based methods, roadmaps. All are out of scope or against the training-free brief.

**Recommended order:** narrative and analysis changes (no compute) → the fused-information design (local prototype,
then the robustness truths on the server) → the operating-envelope experiment including the fused design and RH-CE at
full power → manuscript revision.
