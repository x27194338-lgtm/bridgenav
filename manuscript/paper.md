# Working paper

*Evolving draft. Every claim points to a finding in [findings.md](findings.md) and carries its status.
The LaTeX manuscript in `paper/` will be revised from this once the provisional findings are confirmed on
the server.*

> **Status after the server run of the additions (56f8fcc, analysed 2026-12-17;
> `notes/v2_info_results_analysis.md`).** The abstract below predates it. When it is rewritten:
> - **Confirmed:**
>   - CC-LQG does not match RCP: 18 vs 5 failures in 2,300 runs, Holm p = 0.03.
>   - The navigable current at 1 % risk rises from 0.53 U to 0.81 U, simulated, against a model
>     prediction of 0.75 U.
>   - Under a day-to-day log error, FUS-RCP fails 1/300 against RCP's 65/300.
> - **Must change:** "the results transfer to real survey errors" is true for RCP (22 failures vs LQG's 101
>   in 1,920 runs) but **not** for the fused design (47). Its closed-form risk is under-predicted 23-fold
>   on real errors (F14).
> - The information-robust claim holds only for errors consistent with the model until the error model gains
>   a between-bridge scale.
> - Narrative revision waits for the decision on next steps (analysis note, section 6).

## Working title
**Anticipate and allocate: risk-calibrated passage of ships through consecutive bridge openings under
uncertain river currents**

Alternatives: *What a ship needs to know to pass consecutive bridge openings*; *Information-robust,
risk-calibrated passage planning for ships at consecutive bridge openings*.

## Thesis (one paragraph)
The risk that a ship touches a pier while passing consecutive bridge openings is set by two things:
- what the ship knows, early enough, about the part of the current-prediction error that is coherent over the
  reach (a rotation and rescaling of the whole flow, F1);
- where it spends its rudder correcting it (F3).

A tracking controller sees this error only after it has moved the ship. Feedback that estimates it early
removes most of the risk (F2). Designing that feedback for the clearance kept with a stated probability *at
the piers*, jointly with the plan, adds a consistent tail margin. Tightening a plan around a fixed
conventional feedback does not reproduce this (F3, F4). The remaining risk is then a matter of information
quality. The speed-log errors documented for shipboard Doppler systems erase the benefit of measuring the
current (F6). A design that treats those errors as uncertain and fuses the measured current with the ship's
own drift over ground keeps the full benefit (F7, F8).

## Abstract (draft; numbers marked † are provisional)
- Ships passing consecutive bridge openings plan against a predicted current that is wrong by a few percent and
  a few degrees. At the St. Louis harbour bridges, repeated ADCP surveys show errors of 4–10 % of the flow speed,
  a coherent rotation of up to 3°, and short-range structure that decorrelates within tens of metres.
- With validated manoeuvring models of an inland ship and a tanker, we show that the coherent part of the error
  causes the failures of nominal passage plans: 79–89 % of the clearance variance at the binding piers†.
- We pose passage design as planning the nominal passage together with a causal feedback, for the clearance kept
  at every pier with a prescribed probability.
  - The plan and a feedback on the measured current are optimised jointly by sequential convex programming.
  - The feedback is then re-designed on that plan using everything the ship measures: GNSS position and
    velocity, heading, and a Doppler log whose scale and alignment errors are modelled.
  - Through a closed-form model of the closed-loop dispersion, each feedback design is a second-order cone
    program.
  - A variance decomposition bounds what any feedback on the same measurements could achieve.
- Over 24 benchmark scenes with 100 paired runs each, against independent competitors with the same
  information:
  - feedback that anticipates the coherent error cuts failures by an order of magnitude;
  - designing it for the clearance at the piers raises the 5 % clearance quantile over H2-optimal (LQG)
    feedback in 21 of 23 scenes and removes the failures of the hardest scene;
  - plans tightened around a fixed LQG feedback do not (18 failures in 500 runs, against LQG's 25 and the
    risk-optimal design's 0)†.
- In operational terms, the strongest following current a ship can pass at 1 % predicted contact risk rises
  from 0.53 to 0.75 of its speed†.
- A speed-log error of the size shipboard Doppler systems drift by from day to day (2 %, 1°) erases this
  gain: measured-current feedback fails 74 of 500 runs, 65 % in the strongest current. The bias-aware fused
  design fails 1 of 500 and keeps the envelope at 0.75†.
- The results transfer to real survey-to-survey errors placed in tight openings, and the closed-form model
  predicts both the benefits and the vulnerabilities before any simulation.

## Contributions (revised)
1. **Mechanism.** A calibrated characterisation of current-prediction errors at a real multi-bridge reach,
   and a closed-form decomposition of the resulting clearance risk. The coherent part of the error dominates,
   and tracking cannot anticipate it (F1, F2). *Established (V2) + provisional (L2).*
2. **Method.** Risk-calibrated passage planning with a general information model. The plan and a causal
   linear feedback on any linear measurements (measured current, purified drift history, both) are designed
   for the per-pier clearance quantile. Systematic sensor errors enter the model as uncertain constants. The
   feedback design is an SOCP, joint design uses SCP, and an innovation decomposition gives the prescient bound,
   i.e. the value of each information set. *Implemented; the joint SCP covers the current-only set so far,
   other sets are designed on the joint plan (open decision D1).*
3. **Evidence on what matters**, against competitors with the same information: H2-optimal LQG,
   certainty-equivalent re-planning, state-history covariance steering (HFB), stochastic-MPC-style tightening
   around a fixed feedback (CC-LQG), and ablations.
   - anticipation ≫ allocation > joint design for compatibility (F2–F5);
   - information quality decides robustness (F6–F8);
   - the closed-form model predicts all of these (F6, F9).
   *Mostly established; F4, F7, F8 provisional.*
4. **Practical guidance.** What a ship needs: a modelled log rather than a perfect one, plus its own drift.
   Where the method applies: openings of a few beams, strong currents, high water. Operating envelopes as
   decision support (planned, E3).

## Section plan with the argument of each section

### 1 Introduction
Bridges are the bottlenecks of inland navigation. Real traffic funnels to an 80–90 m lane at the Nanjing spans
and prepares about 2.5 km upstream ([Z]). Full-mission simulation shows that successive non-aligned openings
are the binding constraint in Paris (Mansuy 2023). Authorities close reaches at high water (USCG).
Automated ships need quantified margins, and current predictions err.

Three families of methods exist:
- guidance with current compensation;
- plan-and-track;
- estimate-and-compensate MPC, which is certainty-equivalent and judged by mean tracking error.

None designs for the clearance at the piers or for the information the ship actually has.

Question: *what must a ship know, and how must it act on it, to keep a calibrated margin at consecutive
openings?* Thesis and contributions follow.

### 2 Related work
Organised in [literature.md](literature.md):
- bridge safety (descriptive or simulation-based; no planning under current uncertainty);
- ship control in currents (observer+NMPC dominant; stochastic and tube MPC);
- covariance steering in random fields (state-history feedback, frozen field, toy dynamics) and
  chance-constrained SCP;
- risk-aware flow planning (time and energy at ocean scale);
- shipboard Doppler calibration (scale and misalignment).

Gap: the information pattern, the clearance risk at a sequence of openings, calibrated errors, realistic
sensors.

### 3 Problem
- Reach, hull and current, as now.
- **Sensors (new):** GNSS position and velocity, heading, and a two-axis Doppler log. The log has scale b and
  misalignment ε, constant over a passage and of the documented sizes (calibrated: about 0.3 % / 0.2°;
  day-to-day or uncalibrated: about 2 % / 1°; IMO's ideal-condition limit is 2 % or 0.2 kn).
- Risk: the per-pier quantile objective (z), with passage-level risk evaluated by sampling.
- Failure: contact, grounding, or an unfinished passage.

### 4 Why passages fail
- V2 diagnosis per error component.
- Closed-form variance decomposition at the binding piers (L2, new).
- Scaling: coherent drift grows linearly with distance, field drift with its square root.
- Why stiffer tracking and larger margins cannot help.

### 5 Method
5.1 Closed-loop linear model with augmented error W' = (field, scale, direction, log scale b, log misalignment ε).
5.2 Measurement model y = H W' + ν:
- measured current with the bias loading −R(ψ)[[u, −v], [v, u]](b, ε);
- purified drift history;
- fused (both).

5.3 Risk-optimal causal feedback: SOCP; iterative item selection.
5.4 Joint plan and feedback: SCP (open decision D1: general information sets in the SCP).
5.5 Innovation decomposition: prescient bound per information set, i.e. the value of information.
5.6 Relation to covariance steering (state history), stochastic MPC (fixed-feedback tightening) and LQG
(H2 objective).

### 6 Experiments
One programme organised by claims; see [experiments.md](experiments.md) for the claim map, the factor map
and the pre-specified analysis plan.
- 6.1 Vessels, scenes and the calibrated error model (V2).
- 6.2 Navigators as a factor map: plan × feedback objective × information × log-bias awareness. Competitors:
  - H2-optimal LQG;
  - certainty-equivalent re-planning RH-CE (the mainstream estimate-and-compensate class);
  - state-history covariance steering HFB;
  - stochastic-MPC-style tightening around a fixed feedback, CC-LQG;
  - ablations: V1 family, RCP0, CCP, POL, POL0.
- 6.3 Benchmark: 24 scenes × 100 paired runs (V2 + E1).
- 6.4 Information quality: 11 mis-specified truths (V2 + E2a), speed-log error tiers from the calibration
  literature (E2b), the design prior of the robust feedback (E2c).
- 6.5 Operating envelope: following current 0.4–0.95 U and opening width 3–5 B (E3, E3b), simulated and
  model-predicted (A).
- 6.6 Real errors: survey-to-survey errors in tight openings (V2 + E4) and the St. Louis reach (V2).
- 6.7 Actuator reserve: z_d = 3 vs 4 on the tanker (E5).
- 6.8 Statistics: the 5 % clearance quantile per scene as primary endpoint, exact McNemar on paired runs with
  Holm over the pre-specified comparisons, scene-level sign tests, Clopper-Pearson intervals.

Figures planned:
1. scene geometry;
2. error calibration;
3. mechanism: diagnosis + variance decomposition;
4. anatomy of the risk-optimal feedback (spread shaped at the openings);
5. benchmark margins (5 % quantile per scene);
6. information quality (sensor tiers);
7. **operating envelope**, the headline figure;
8. real errors and St. Louis;
9. prediction vs simulation.

### 7 Results (order = the argument)
1. Mechanism (F1).
2. Anticipation (F2).
3. Allocation, and why tightening does not substitute for it (F3, F4).
4. Compatibility and joint design (F5).
5. Information quality and fusion (F6–F8).
6. Prediction and its limits (F9).
7. Real errors and St. Louis (F12).
8. Actuator use and saturation (F10).
9. Computation.

Margins are the primary endpoint; failure counts are secondary, with their concentration disclosed (F11).

### 8 Discussion
- Practical requirements: log calibration *or* fusion; GNSS heading.
- Operating envelopes and go/no-go.
- Value of information for sensor investments.
- Relation to pilots' practice: the AIS funnel as a parallel and a testable prediction.
- Limitations: saturation, real-error calibration (2–4×), stationary field, no pier wakes, simulation only, two
  hulls.

## Open decisions
- **D1. Joint design for the fused information set. Provisionally decided: not needed.**
  - The fused feedback is designed on RCP's joint plan, which was planned for current feedback.
  - In 5 scenes FUS-RCP matches or beats RCP nominally: 0 failures, larger 5 % clearance in 4/5 scenes.
  - RCP's plan makes every risk-optimal feedback work, whatever its information (F5).
  - The method is therefore stated as: joint plan, then the risk-optimal feedback for the ship's actual
    information.
  - Revisit if E1 shows a shortfall, e.g. on the tanker.
- **D2. Rudder use and saturation** (F10). Report it, plus a cheap mitigation: a stricter reserve for slow, large
  ships, or a passage-level saturation check by sampling. A new controller class is not needed.
- **D3. Primary endpoint.** The 5 % clearance quantile per scene, plus failure rate against difficulty (E3).
  Pooled failure counts become secondary.
- **D4. Scope of the second hull.** Keep KVLCC2 as a validated large, slow-responding hull. It exposes the
  saturation limit and need not stand for inland traffic.
