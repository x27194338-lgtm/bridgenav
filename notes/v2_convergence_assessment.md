# Where the research stands and what it takes to finish (2026-12-18)

*Written after the follow-up server run (`04105b7`). It replaces the "next steps" of
`v2_info_results_analysis.md` section 6. Claim ledger: `manuscript/findings.md`. Paper blueprint:
`manuscript/paper.md`.*

## 0. Summary
- **Experiments: finished.** The V2 programme holds 8,281 cases and 143,174 paired Monte Carlo runs, all
  verified complete. Submission needs no further server run.
- **Follow-ups: mostly against their pre-registered expectations.** They leave the core result standing and
  sharpen two of its limits:
  - A between-bridge term in the error model makes the predicted risk honest on real errors. It makes no
    design safer, except the tightening design CC-LQG.
  - In physically simulated flows of moderate strength, no design fails.
- **Most compelling contribution.** Risk-calibrated passage design raises the navigable current at
  consecutive bridge openings by about 50 % over every competitor class.
  - A closed-form model explains the gain, predicts it and bounds it.
  - The gain survives real survey-to-survey errors.
  - A 1° speed-log misalignment erases it.
- **Paper: about one third written in usable form.**
  - The LaTeX draft predates all three V2 server runs, and its numbers are placeholders.
  - Its abstract makes claims that were refuted since.
  - Remaining work: a rewrite around seven claims, ten figures generated from the archived results,
    reference verification and an independent review. That is four to six working sessions plus the
    authors' read-through, and no server time.

## 1. The follow-ups, graded under the pre-registered rules (`manuscript/experiments.md` section E)
**Integrity.**
- `check_complete.py --set followup`: 1,344 + 180 + 432 cases, none missing or short. Six no-plan cases are
  counted as failures.
- The report rebuilds byte-identically from the raw records.

### M1. Real survey errors with the between-bridge (mid-scale) model, 192 configurations x 7 navigators x 10 runs
| pre-registered expectation | result | verdict |
|---|---|---|
| HIST-RCP improves | 100 → 58 failures; fewer in all three survey pairs; configurations 15:6, p = 0.078 | not supported (consistent direction, p > 0.05) |
| FUS-RCP improves | 47 → 58; configurations 6:7 | not supported |
| RCP no worse | 22 → 34; configurations 8:4 (p = 0.39); worse in two of three pairs | no significant change; the point estimate is worse |
| observed / predicted closer to 1 | closer for 6 of 7 designs: RCP 1.8 → 0.8, HIST-RCP 3.3 → 0.8, LQG 1.9 → 0.9, HFB 2.3 → 0.6, CC-LQG 2.3 → 0.5, FUS-RCP 23 → 2.4; POL 2.3 → 2.8 | supported (descriptive) |

- **Strict rule.** Only one effect passes it: CC-LQG improves from 107 to 32 failures (configurations 12:2,
  p = 0.013, all three pairs).
- **Ranking under the mid-scale model:** CC-LQG 32 ≈ RCP 34 < POL 50, HFB 57, HIST-RCP 58, FUS-RCP 58 <
  LQG 82.
  - None of RCP's comparisons passes the strict rule.
  - FUS-RCP is worse than RCP: configurations 0:7, p = 0.016; worse in two pairs, tied in the third.
- **F12 re-checked under the strict rule (V2 model).**
  - RCP has fewer failures than LQG, HFB, CC-LQG and HIST-RCP in each of the three pairs: 2/12/8 against
    49/16/36, 40/24/52, 14/53/40 and 26/30/44.
  - Configuration-level p ≤ 0.017. F12 stands.
- **Why the mid-scale model hurts RCP** (exploratory, from the run records):
  - Net, RCP has 12 more failures. Of these, 11 come from one pairing: forecast 2016, truth 2024
    (12 → 23).
  - In that pairing the failures move from bridge 2 (11 of 12) to bridge 1 (20 of 23).
  - Its out-of-sample model is fitted without the 2024 survey, i.e. on the 2016/2020 pair alone. It has no
    global rotation, only 2.0° varying over 200 m; the V2 model gave a global 2.4°.
  - The feedback therefore discounts the current it measures on the approach, which in this pairing
    persists into bridge 1.
  - The same pairing produces 20 of CC-LQG's 22 and 20 of HIST-RCP's 22 bridge-1 failures under the
    mid-scale model (LQG: 14 of 34).
  - With three surveys, each out-of-sample fit rests on one pair, and its global part is poorly determined.

### M2. Synthetic between-bridge truth (GMS D3, 300 runs per cell)
| pre-registered expectation | result | verdict |
|---|---|---|
| history designs fail under a between-bridge truth with V2's model | HIST-RCP 24 vs 1 (p = 1.5e-6); HFB 54 vs 26 (p = 4e-5) | supported |
| ... and recover with the right model | HIST-RCP 24 → 18 (p = 0.26); HFB 54 → 42 (p = 0.036); LQG 52 → 35 (p = 0.003) | not supported for HIST-RCP; partly for HFB and LQG |
| small cost of the mid-scale model if V2's was right | RCP 0 → 7 (p = 0.016), HIST-RCP 1 → 16 (p = 3e-4), LQG 17 → 29 (p = 0.036) | not supported: the cost is significant |

- Every design fails more against a between-bridge truth than against a global rotation of the same size
  (paired p ≤ 0.002 for each); the differences arise at 0.8 U.
- RCP and FUS-RCP keep the fewest failures in every truth/model combination: RCP 13 / 10 against LQG 52 / 35
  and HFB 54 / 42 (V2 model / right model).

### H. Shallow-water flows (ANUGA; 39 flows, 4,104 runs)
- **H0.** The gate fails in all three scenarios: the fitted between-bridge length is below 3 times the local
  length, so there is no claim about a mid-scale term.
  - Fitted errors: scale sd 10–16 %; a rotation of 1.5–2.3° varying over 100–125 m with no global part;
    local 0.8–1.0°.
- **H1. No navigator fails**, tracking-only V1 included. There is one failure in 4,104 runs (FUS-RCP@v2).
  - Every pre-registered comparison is a tie; none can be supported.
- **5 % clearance, pooled:** RCP@v2 5.3 m, RCP 5.2, FUS-RCP 5.1, HIST-RCP 4.7, HFB 4.6, CC-LQG 4.3, LQG 4.2,
  POL 3.8, RH-CE 3.4, V1 0.8.
  - The ordering is not uniform. Upbound, RCP has the smallest margin of all designs (5.8 m against
    7.4–10.6 m).
- The closed-form risk is conservative here: V1 was expected to fail 21.5 times in down_050 and failed 0
  times.
- **Reading (post hoc).**
  - The physically generated forecast errors lack the reach-wide rotation found in the real survey pairs,
    and the passages stay far from the limit.
  - This is consistent with F1: only the reach-coherent error makes passages fail.
  - H is therefore a moderate-flow check, not a test of the designs.

## 2. What the whole programme supports: the final claim set
| claim | findings | status | key evidence |
|---|---|---|---|
| **C1 Mechanism.** The reach-coherent part of the current-prediction error makes tracked passage plans fail; tracking cannot anticipate it | F1 | established | 79–89 % of the clearance variance at the binding piers; per-component diagnosis |
| **C2 Anticipate.** Feedback on the measured current removes most of the risk | F2 | established | V1 → LQG: 174 runs fail only with V1, 8 only with LQG |
| **C3 Allocate.** Designing the feedback for the clearance at the piers adds a tail margin that tightening around a fixed feedback or certainty-equivalent re-planning does not reproduce; joint planning keeps plan and feedback compatible | F3–F5 | established (errors drawn from the model) | 5 % clearance above LQG's in 21/23 scenes; RCP vs CC-LQG 5:18 runs, Holm p = 0.032 |
| **C4 Operating envelope (headline).** The current passable at 1 % failure rises from 0.53 U to 0.81 U (+50 %); the closed form predicted 0.75 U; the prescient bound is a go/no-go test | F13, F16 | established (nominal log) | 100 runs per point; width sweep |
| **C5 Real errors.** RCP has the fewest failures on real survey-to-survey errors in every survey pair; the model under-predicts that risk 1.8-fold; a between-bridge term makes the prediction honest but makes no passage safer for RCP | F12, F14, F17 | established; the between-bridge part descriptive | 22 vs 101–116 failures; obs/exp 0.8 with the term |
| **C6 Information.** A 1° log misalignment erases the gain (tolerance between 0.2° and 1°, computable in closed form). Bias-aware fusion protects under errors consistent with the model but doubles the failures under real errors; hence: calibrate the log | F6, F15, F7, F8 | established with stated scope | 65/300 vs 1/300 failures; real errors 47 vs 22 |
| **C7 Actuator.** Saturation is the residual failure mode; a hull-specific rudder reserve removes it | F10 | established | z_d = 4: 5 → 0 failures |

Supplementary material: the physically simulated flows (F18), every ablation and every pre-registered
comparison, whatever its outcome.

### The most compelling contribution
Design the passage and its current feedback for the clearance kept at the piers.
- This raises the strongest current in which a ship can pass consecutive bridge openings at 1 % risk by
  about 50 %.
- A closed-form dispersion model explains why: anticipate the coherent error, and allocate the correction to
  the openings.
- The same model predicts the limit before any simulation, and bounds what any causal design on the same
  measurements could achieve.
- The advantage survives real survey-to-survey errors.
- A 1° speed-log misalignment erases it.

Why this is the contribution, rather than one of the other claims:
- It is an operational quantity: the current at which a passage stops being safe, which is what high-water
  closures regulate. It is not a failure count on chosen scenes.
- It survives every check: errors drawn from the model, the envelope sweep, real errors under the strict
  rule, and the CC-LQG and RH-CE competitors.
- The other claims are its explanation (C1–C3), its conditions (C6, C7) and its limits (C5).

**Where the novelty lies.** RCP is our method, and the paper proposes it as such (FUS-RCP is its bias-aware
variant).
- **Borrowed, and credited on the first page:** its convex machinery, i.e. affine (purified-output)
  disturbance feedback and chance-constrained covariance steering by SCP.
- **Ours:** the method built from that machinery for this problem.
  - The measured-current information, with the log bias modelled.
  - The per-pier clearance objective.
  - The closed-form dispersion through a current field sampled along the passage.
  - The joint SCP with a rudder reserve.
  - The prescient bound.
- **Against the closest prior class** (state-history covariance steering in random fields, HFB): the 1 %
  limit rises from 0.60 to 0.81 U, and real-error failures fall from 116 to 22.
- Claiming new control theory would be refuted by any control reviewer. Claiming a new method for this
  problem, on credited foundations, is both true and the usual profile of an Ocean Engineering paper.

### What changed in the narrative since the last draft
- **"Information-robust" is no longer a headline.** FUS-RCP is the remedy for log misalignment under errors
  consistent with the model, and it is reported with its real-error trade-off.
- **"The results transfer to real survey errors"** holds for RCP only.
- **New: the error model plays two roles.**
  - For design with measured-current feedback, assuming a coherent error is the robust choice: overstating
    coherence cost RCP little (M2: 13 vs 10 failures, p = 0.51), while understating it cost RCP (M2: 0 → 7;
    M1: the 2016 → 2024 pairing).
  - For stating the risk, the between-bridge term is needed.
  - Option O1 below would test the two roles together.
- **Physically simulated moderate flows: everything passes.** This is reported as the regime where the
  choice of design does not matter.

## 3. How close is a strong Ocean Engineering paper?
| criterion | standing |
|---|---|
| relevance to OE | high: bridge allision, inland automation, high-water limits |
| rigour of the evidence | high: paired runs, pre-registered analysis, real survey errors, negative results reported; far above the field's norm (e.g. Wang 2025: synthetic disturbances, 10 repetitions) |
| competitors | complete: one per literature class with the same information (V1 plan-and-track, ILOS, RH-CE, LQG, CC-LQG, HFB) |
| realism | medium: validated hull models (KVLCC2 MMG, GMS), real errors from ADCP surveys, real ENC geometry at St. Louis; but a synthetic geometry family, and the main benchmark draws its truths from the planner's model |
| novelty | moderate, at the level of formulation; the positioning is not yet written |
| narrative | too broad: 16 findings and 17 navigators; it must narrow to 7 claims and 8 navigators in the main text |
| manuscript | a LaTeX draft of about 13,000 words that predates the V2 server runs (`9ce131d`, `56f8fcc`, `04105b7`); problem, method and related work largely reusable; abstract, introduction, experiments, results and discussion need a rewrite |

**Verdict.** The science is done; the paper is not. With the claims above, the paper can be a solid-to-strong
OE contribution. Its weak points are typical of the journal and can be argued:
- stylised geometry;
- a single real site;
- novelty at the level of formulation.

## 4. What remains
### Frozen
- No new server experiments, navigators, error models or benchmarks before submission.
- A further run is justified only by a reviewer's request. Two such runs are ready in the code: a stronger-flow
  hydro scenario, and more of the information line.

### Required work packages
| # | package | output | effort |
|---|---|---|---|
| W1 | claim freeze and blueprint | this note; `manuscript/paper.md`; `manuscript/findings.md` | done |
| W2 | figures and number macros generated from the archived results | a figure script, `paper/figures/*`, a macro file with provenance | 1–2 sessions |
| W3 | rewrite: abstract, highlights, introduction with the positioning, experiments, results in claim order, discussion | `paper/sections/*.tex` | 2–3 sessions |
| W4 | references: verify every DOI; add the affine-feedback and covariance-steering lineage | `paper/refs.bib`, `paper/dois.txt` | within W3 |
| W5 | consistency check (every number from a script) and an independent fresh-eyes review | review note and fixes | 1 session |
| W6 | authors' read-through; author details; cover letter; release plan (public repository and archived snapshot at acceptance) | submission | the authors |

### Optional (local and small, and only if it completes a claim already in the paper)
- **O1. Re-certify RCP's V2 designs on the 192 real-error configurations** under the mid-scale model, in
  closed form, without simulation.
  - If observed / predicted comes out near 1, "design with the coherent model, state the risk with the
    between-bridge model" becomes a tested recommendation.
  - Re-planning 192 cases takes about 20 minutes on 6 cores.
- **O2. Anchor the benchmark geometry** to documented reaches in a table (spacing, offset and width in ship
  units). St. Louis's 210–315 m spacing already matches D = 2–3 L.

### Reviewer objections to answer in the text
1. *"This is affine disturbance-feedback stochastic MPC, or covariance steering."*
   - The policy class, yes; cite it.
   - New are the problem class, the information structure with sensor bias, the prescient bound, the
     evidence and the envelope.
2. *"The benchmark truth is the planner's own model."*
   - The real-error test, consistent in all three survey pairs.
   - The envelope sweep.
   - The physics-based flows, as a moderate-flow check.
3. *"One real site, no physical tests."* Validated hull models and real ADCP data; stated as a limit.
4. *"Real time?"*
   - Plan and feedback gains are computed before the approach: median 31 s for the GMS and 248 s for the
     tanker per passage.
   - Online, the law is a precomputed affine map.
5. *"Missing physics: wind, bank and pier suction, squat, traffic."* Stated as limits; the method accepts any
   additive disturbance model.
6. *"It depends on the error model."* Yes, and that is a result (C5), with the practical rule above.

### Definition of done
A PDF in which:
- every number is generated from the archived results;
- every claim maps to a finding with its status;
- every reference is verified;
- an independent review finds no major issue;
- the repository reproduces the figures from the archived results.
