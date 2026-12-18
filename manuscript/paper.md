# Working paper: converged blueprint (2026-12-18)

*The claim set is frozen and the experiments are closed. Assessment and plan:
`notes/v2_convergence_assessment.md`; evidence: [findings.md](findings.md).*

The LaTeX manuscript in `paper/` will be rewritten from this blueprint (work packages W2–W5). The current
draft predates all three V2 server runs. Its numbers are placeholders, and its abstract claims that
"feedback on the ship's own deviations is fragile", which was refuted since. Every number in the final text
will come from a script run on the archived results.

## Title
**Risk-calibrated passage planning for ships through consecutive bridge openings under uncertain river
currents** (unchanged). "Anticipate and allocate" serves as the organising phrase in the abstract and the
introduction.

Alternative: *Anticipate and allocate: risk-calibrated passage planning raises the navigable current at
consecutive bridge openings*.

## Thesis
At consecutive bridge openings, the current-prediction error that matters is the part coherent over the
reach. A tracking controller corrects it only after it has moved the ship.

Our method, risk-calibrated passage planning (RCP), does two things:
- **Anticipate.** Feed back the current the ship measures.
- **Allocate.** Design that feedback, jointly with the plan, for the clearance kept at the piers with a
  stated probability.

RCP raises the current a ship can pass at 1 % risk by about 50 % over every established class of method.
Its closed-form dispersion model explains the gain, predicts it and bounds it.

The gain depends on information:
- A 1° speed-log misalignment erases it.
- On real survey-to-survey errors it survives with a coherent design model.
- The risk the model states is honest only when the model resolves the rotations that change between the
  bridges.

## Target abstract (about 250 words; numbers will come from the macro file)
Ships passing consecutive bridge openings plan against a predicted river current that is wrong by a few per
cent and a few degrees. We use validated manoeuvring models of an inland motor vessel and a tanker, and
current-prediction errors calibrated from three ADCP surveys at the St. Louis harbour bridges. With them we
show that the part of this error that is coherent over the reach makes tracked passage plans fail, and that
the clearance it costs is decided at the piers.

We propose risk-calibrated passage planning (RCP). It designs the passage together with a causal feedback
on the current the ship measures, for the clearance kept at every pier with a prescribed probability. A
closed-form model of the closed-loop dispersion turns each feedback design into a second-order cone program
and the joint design into a sequence of them. It also bounds what any causal feedback on the same
measurements can achieve.

We compare against one competitor from each established class, with the same information: H2-optimal
feedback, stochastic-MPC-style tightening around a fixed feedback, certainty-equivalent re-planning, and
state-history covariance steering. RCP raises the strongest following current that the inland vessel passes
at 1 % failure from 0.53 to 0.81 of its speed; the closed form predicted 0.75. On real survey-to-survey
errors it fails in 22 of 1,920 runs, against 101–116 for the H2, tightening and state-history competitors,
in each of the three survey pairs.

Two conditions bound the gain:
- A speed-log misalignment of 1°, within documented day-to-day drift, erases it. A bias-aware variant that
  also feeds back the ship's drift (FUS-RCP) restores it only for errors consistent with the model.
- The model's stated risk is honest on real errors only if the model resolves rotations of the flow that
  change between the bridges. Designing for a coherent error remains the safer choice.

The prescient bound turns the analysis into a go/no-go test.

## Highlights (85 characters at most)
- Current errors coherent over the reach make tracked bridge passages fail.
- Risk-calibrated passage planning designs plan and feedback for pier clearance.
- It raises the passable current by 50 % and holds on real ADCP survey errors.
- A closed-form dispersion model predicts that limit and bounds any design.
- A 1° speed-log misalignment erases the gain: calibrate the log first.

## Claims → findings → figures
| claim | findings | main-text evidence | figure / table |
|---|---|---|---|
| C1 Mechanism: the reach-coherent error makes tracked plans fail | F1 | component diagnosis; variance decomposition (79–89 %) | Fig. 3 |
| C2 Anticipate: current feedback removes most of the risk | F2 | V1 → LQG 174:8 runs | Fig. 5, Table 3 |
| C3 Allocate: risk-optimal feedback adds the tail margin; tightening and CE re-planning do not; joint planning for compatibility | F3, F4, F5 | 21/23 scenes; RCP vs CC-LQG Holm p = 0.032; anatomy | Figs. 4–5, Table 3 |
| C4 Operating envelope (headline) and go/no-go bound | F13, F16 | 0.53 → 0.81 U; width sweep; bound −0.24 / +0.94 m | Figs. 6–7 |
| C5 Real errors: RCP leads in every survey pair; the error model's two roles | F12, F14, F17 | 22 vs 101–116; obs/exp 1.8 → 0.8 | Fig. 8, Table 4 |
| C6 Information: log-misalignment hazard and tolerance; fusion and its scope | F6, F15, F7, F8 | 65/300 vs 1/300; real errors 47 vs 22 | Fig. 9 |
| C7 Actuator reserve and computation | F10 | z_d = 4: 5 → 0 failures; RCP median 31 s (GMS), 248 s (tanker) | Table 5 |
| Prediction and its limits (runs through C4–C6) | F9 | obs/exp under model-drawn and real errors | Fig. 10 |
| Moderate physical flows (supplementary) | F18 | one failure in 4,104 runs | Table A |

## Contributions (as the introduction will state them)
1. **Method (ours): risk-calibrated passage planning (RCP)**, with a bias-aware variant, FUS-RCP.
   - The passage plan and a causal feedback on the measured current (GNSS minus speed log) are designed
     jointly. The design target is the hull-to-pier clearance kept at every pier with a stated probability,
     under a current error calibrated from repeated ADCP surveys.
   - A closed-form model of the closed-loop dispersion through the current field sampled along the passage
     makes each feedback design a second-order cone program, and the joint design a sequence of them (SCP).
     A rudder reserve guards against saturation.
   - The speed log's scale and misalignment errors enter as uncertain constants. FUS-RCP fuses the measured
     current with the ship's drift history.
   - The prescient bound gives the value of an information set, and with it a go/no-go test.
   - **Borrowed, and credited as such:** the convex machinery. That is affine (purified-output)
     disturbance feedback (Ben-Tal et al. 2004, 2006; Goulart et al. 2006; Skaf & Boyd 2010) and
     chance-constrained covariance steering by SCP (Okamoto et al. 2018; Ridderhof & Tsiotras 2022).
   - **Closest prior method:** covariance steering through a Gaussian random field (Ridderhof & Tsiotras 2022;
     REVISE, Rose et al. 2025), which feeds back the vehicle's state. HFB represents this class. RCP's
     measured-current information and pier-clearance objective raise the 1 % limit from 0.60 to 0.81 U and
     cut real-error failures from 116 to 22.
2. **Analysis of the method** (2026-12-18, after critical checks; `notes/v2_method_theory.md`; written into
   `paper/sections/05_method.tex` §5.3 and `07_results.tex` §7.4; F19–F21).
   - **The tools are known and cited:**
     - Proposition 3 (allocation) is Hsieh, Skelton & Damra (1989) for the quantile objective;
     - Proposition 4 (information and timing bounds) is the innovations identity behind minimum-variance
       bounds (Kailath 1968; Harris 1989; Desborough & Harris 1993) plus the perfect-information
       relaxation (Madansky 1960; Brown et al. 2010).
   - **What is claimed is what they show about RCP** (20 GMS scenes; tanker pending):
     - its gain over same-information designs (LQG, CC-LQG) is allocation of a scarce rudder to the binding
       clearances. Oracle-tuned designer weightings fall 0.2–2.7 m short, growing with the current (F19).
     - With the measured current, RCP reaches its information bound (timing ≤ 0.04 m, structure 0). The
       rudder reserve is the only gap, 0–1.5 m (F20).
     - The measured current is not more informative than the drift. It is model-free and timely; the drift
       history wins only with near-exact dynamics models (model error below about 0.2–0.35 m / 0.2–0.35°)
       and under log misalignment. The two are complementary (F21).
   - **Removed after the checks:**
     - "causal equals clairvoyant" as a general information law;
     - "same information, different timing";
     - the ℓ/d law.
3. **Mechanism.** The reach-coherent part of the error causes the failures, and tracking cannot anticipate
   it (C1).
4. **Evidence on what matters.** Against one competitor per class with the same information, the gain comes
   from anticipating and allocating (C2, C3). It becomes an operating envelope (C4) and transfers to real
   errors (C5).
5. **Practical rules.**
   - Calibrate the log, or the gain is lost (C6).
   - Choose a hull-specific rudder reserve (C7).
   - Design for a coherent error, and state the risk with a model of between-bridge rotations (C5).
   - Use the prescient bound to decide go or no-go (C4).

## Navigators
- **Ours (2):** **RCP** and its bias-aware variant **FUS-RCP**.
- **Competitors in the main text (6),** one per literature class and with the same information:
  - V1 (plan and track);
  - ILOS (guidance with current compensation);
  - RH-CE (certainty-equivalent re-planning);
  - LQG (H2-optimal current feedback);
  - CC-LQG (stochastic-MPC-style tightening around a fixed feedback);
  - HFB (state-history covariance steering, the closest prior class).
- **Ablations (appendix, one table):** V1-STIFF, V1-LQI, V1-RH, POL, POL0, RCP0, CCP, HIST-RCP, FUS-V1.
  HIST-RCP also appears in C5, because it shows the between-bridge hazard.

## Section plan (main text about 11,500 words)
| section | content | source | words |
|---|---|---|---|
| 1 Introduction | bridges as bottlenecks; the question "how strong a current, at what risk?"; contributions | rewrite of 01_intro | 1,100 |
| 2 Related work and positioning | bridge safety; ship control in currents; affine disturbance feedback, SMPC and covariance steering; risk-aware flow planning; Doppler-log calibration | 02_related + the lineage paragraph | 1,000 |
| 3 Problem | reach, hulls, current and its prediction error, sensors with log bias, risk | 03_problem + sensors | 1,200 |
| 4 Why passages fail | diagnosis, variance decomposition, scaling (C1) | 04_failure | 800 |
| 5 Method | dispersion; risk-optimal causal feedback (SOCP); joint plan (SCP); information sets and bias; prescient bound | 05_method + notes/v2_method.md | 2,200 |
| 6 Experimental design | scenes and site; error models; navigators (Table 1); benchmark, envelope, real errors, information tiers; statistics and pre-registration | rewrite of 06_experiments | 1,400 |
| 7 Results | 7.1 anticipate and allocate (C2, C3); 7.2 envelope and go/no-go (C4); 7.3 real errors (C5); 7.4 what the ship must know (C6); 7.5 predicting the risk (F9); 7.6 actuator and computation (C7) | rewrite of 07_results | 3,300 |
| 8 Discussion | practical rules; the two roles of the error model; moderate flows (F18); limitations | rewrite of 08_discussion | 1,000 |
| 9 Conclusion | | rewrite | 350 |
| Appendices | A dispersion derivation; B navigator details; C supplementary results (every pre-registered comparison, M2, H) | appendix_a + new | |

## Figures and tables
| # | content | data | status |
|---|---|---|---|
| Fig. 1 | St. Louis reach (ENC) and the synthetic two-bridge scene | fig_site, fig_scene (V2) | exists; restyle |
| Fig. 2 | survey-to-survey errors; rotation along the reach, global vs between-bridge fits | calib_current.json, calib_rotation.json | new |
| Fig. 3 | failures by error component; clearance-variance decomposition | rcp_diag; evidence/mechanism_decomp.csv | new |
| Fig. 4 | anatomy: lateral spread along the passage, RCP vs LQG | fig_rcp_anatomy | exists |
| Fig. 5 | 5 % clearance per scene, all main-text navigators | rcp_bench, rcp_bench_extra, rcp_info_bench | update |
| Fig. 6 | **operating envelope**: failure rate vs current, simulated and predicted | rcp_envelope; evidence/envelope_D3*.csv | finalise |
| Fig. 7 | width sweep with the prescient bound | rcp_envelope_width; rcp_info_analytic | new |
| Fig. 8 | real errors: failures per survey pair and bridge, V2 vs between-bridge model | rcp_semireal, rcp_info_semireal, rcp_semireal_mid | new |
| Fig. 9 | log-error tiers: RCP, FUS-RCP, LQG | rcp_sensor, rcp_info_robust | new |
| Fig. 10 | predicted vs observed failures (model-drawn and real errors) | all | new |
| Table 1 | navigators: plan x feedback objective x information x bias awareness x literature class | | new |
| Table 2 | error-model and sensor parameters | calib files | new |
| Table 3 | benchmark: failures, 5 % clearance, paired tests (Holm) | rcp_summary, info_summary | update |
| Table 4 | real errors per survey pair, both error models | followup_report | new |
| Table 5 | rudder reserve and computation time | rcp_reserve; plan records | new |
| Table A | physically simulated flows | followup_report | new |

## Decisions
- **D1. Joint design for the fused information set: not needed.** The fused feedback is designed on RCP's
  joint plan (F5).
- **D2. Saturation.** Report it, with the hull-specific reserve (z_d = 4 for the tanker; F10).
- **D3. Primary endpoints.** The 5 % clearance per scene and the operating envelope. Pooled failure counts are
  secondary, and their concentration is disclosed (F11).
- **D4. Second hull.** KVLCC2 stays, as a validated large, slow-responding hull that exposes saturation.
- **D5 (new). Experiments are closed.** A further run happens only at a reviewer's request.
- **D6 (new). Main text has eight navigators;** ablations go to an appendix table.
- **D7 (new). Information line.**
  - FUS-RCP is the remedy for log misalignment under model-consistent errors, reported with its real-error
    trade-off.
  - "Information-robust" is not a headline.
- **D8 (new). The physically simulated flows are a moderate-flow check:** one paragraph in the discussion and
  Table A. They are not presented as a test of the designs.
- **D9 (new). Option O1** (closed-form re-certification of RCP's V2 designs under the between-bridge model) is
  done during W2 only if it fits in half a day. Otherwise the recommendation in F17 is stated as untested.

## Out of scope for this paper
- New navigators, error models, benchmarks or hydro scenarios.
- RL or distributionally robust MPC.
- A receding-horizon RCP.
- Value-of-information studies beyond the prescient bound; these could seed a second paper on what a ship
  needs to know.

## FINAL MANUSCRIPT DESIGN (2026-12-18, after studying Wang 2025 OE, Zuo 2026 OE, REVISE)
**Lessons adopted:**
- Deficiency-driven method: the standard plan-and-track approach fails in three named ways (§4), and each RCP
  component answers one.
- One architecture figure early (Fig. 2, method diagram), with the subsections mirroring it.
- A literature matrix with a "this work" row (Table 1, §2), whose columns express mechanism: information fed
  back, design objective, plan–feedback coupling, risk quantified.
- Headline comparison early in the results.
- Numbers in the abstract and the conclusion; numbered findings in the conclusion; explicit limitations.
- Scope of the novelty stated plainly (the theory's identities are cited, not claimed).
- Operational outputs: the navigable-current limit, the log tolerance, go/no-go.

**Avoided:**
- figure catalogues and repeated per-case figures (small multiples or one summary figure instead);
- claims against untested methods;
- drifting names;
- decorative realism;
- self-consistency presented as validation.

**Figures (main text, 7):**
1. Site and scene: `fig_site` + `fig_scene`.
2. Method diagram (TikZ).
3. Anatomy: `fig_rcp_anatomy`, recoloured, without the dual axis.
4. Benchmark gain per competitor: `fig_bench_gain`.
5. Operating envelope (headline): `fig_envelope`.
6. Margin budget and shadow prices: `fig_budget`.
7. ~~Log-error tiers: `fig_log_tiers`~~ — merged into the robustness table (Table 8) after the independent
   review (2026-12-18); the operating-envelope headline moved from the 1 % to the 5 % level, because 100 runs
   per point do not resolve 1 % (`manuscript/evidence/envelope_ci.md`). See findings, "Corrections after the
   independent review".

Colours are fixed: RCP blue, LQG orange, FUS-RCP aqua, others grey. Figures 3–7 are generated by
`experiments/v2/paper_figures.py` and `fig_rcp_anatomy.py` into `paper/figs`.

**Tables (main text):**
1. Literature matrix.
2. Vessels.
3. Diagnosis by error component (§4).
4. Navigators.
5. Benchmark: pooled failures, 5 % clearance, paired tests.
6. Margin budget.
7. Real survey errors by survey pair.
8. Robustness to mis-specified errors.

**Appendices:** physics; proofs; LQG design; supplementary results (per-scene benchmark, St. Louis site,
follow-ups M1/M2/H, ablations).

**Evidence selection:** every main-text item answers one question.
- Does RCP beat each class of method? (§7.1)
- What operating limit does it buy? (§7.2)
- Why does it work, and what limits it? (§7.3)
- Does it hold on real errors? (§7.4)
- What information does it need, and how robust is it? (§7.5)
- Can its risk be predicted, at what cost, and with what actuator? (§7.6)


## FINAL FIGURE SET (2026-12-18 evening; supersedes the list above)
1. `fig_passages` (Introduction): 100 benchmark passages of V1, LQG, RCP in plan view, contacts as hull outlines.
2. `fig_stl` (Section 3.2): St. Louis survey-to-survey direction errors with the reach map.
3. `fig_policy` (Section 4.2): causal gain matrices LQG vs RCP and the lateral dispersion they leave.
4. `fig_bench` (Section 6.1): per-scene tail-clearance gain over competitors, baseline and ablations.
5. `fig_envelope` (Section 6.2): failure rate vs current and the 5 % envelope with intervals and predictions.
6. `fig_limits` (Section 6.3): shadow prices along the passage; distance to the perfect-information bound.
All from `experiments/v2/figures_paper.py` (data: `figdata.py`); tables: literature, navigators, benchmark,
measured errors, robustness (main text); vessels, margin budget, error components, error-model structure
(appendix).

## FIGURE SET, MARITIME IDENTITY (2026-12-18 night; supersedes the lists above)
`experiments/v2/figures_maritime.py`: fig_passages (scene + close-ups), fig_stl (chart, error fields, profile),
fig_concept (anticipate / allocate / reserve), fig_bench, fig_envelope, fig_budget. The earlier gain-matrix figure
(fig_policy) and the shadow-price panel are replaced by fig_concept.
