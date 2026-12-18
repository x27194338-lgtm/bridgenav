# RCP as a method: an independent assessment (2026-12-18)

> **Superseded in part (same day) by `notes/v2_method_theory.md`, after critical checks on 20 scenes and a
> second prior-art check.**
> - Sections 2.4 and 3 overstate:
>   - "same information, different timing" is refuted as stated;
>   - the drift history's timing loss comes mainly from model error;
>   - the ℓ/d law is refuted.
> - The theory uses known identities (Hsieh et al. 1989; Kailath 1968; Harris 1989; Madansky 1960). Novelty
>   is claimed only for what they show about RCP (F19–F21).

*The user's questions:*
- *Is RCP's methodological contribution substantial?*
- *Where does its advantage come from?*
- *Is a deeper insight or improvement worth pursuing within the same direction?*
- *What is necessary for a strong method paper, and what can be future work?*

*Evidence used:*
- *the archived results;*
- *a literature check of the closest work (the decisive citations re-verified in OpenAlex);*
- *new analytic checks on five benchmark scenes (`experiments/v2/allocation_duality.py`).*

## 0. Verdict
- **As framed today, the paper argues RCP's novelty mainly from experiments and problem formulation.** A
  control reviewer can map every computational ingredient to prior work (section 1).
- **RCP does have an original core, on the information side:**
  - causal feedback on noisy measured samples of the current field along the path (GNSS minus speed log,
    with the log's bias modelled), designed jointly with the plan for pier-clearance quantiles;
  - the prescient bound.

  No published counterpart was found for either.
- **RCP's competitive advantage comes mainly from allocation, which is a known type of result.**
  - The risk-optimal feedback is exactly an H2 feedback whose output weights are the shadow prices of the
    binding piers and of the rudder reserve. This was verified on five scenes to a relative difference of
    5e-4 or less.
  - The best hand-tuned weighting falls 1.5–3.5 m short of it (section 2).
- **The original channel has a measurable property (sections 2.3–2.4).** With the measured current,
  causality costs nothing: the causal design reaches the bound of a clairvoyant linear controller to within
  0.03 m. With the drift history, which has the same information content, causality costs 0.7–1.0 m. What
  is left is the price of the rudder reserve, up to 1.35 m.
- **So the method becomes substantial through theory, not through another optimiser.** The theory should
  state:
  - how the original information channel and the allocation work together (Theorem 1);
  - how far the design is from what the information allows (Proposition 2);
  - where the remaining margin is lost (Proposition 3).

  These need no server runs (section 3).
- **The obvious method extensions are routine in control terms** (section 4):
  - robustness to a set of error covariances;
  - optimal allocation of the rudder reserve.

  Section 2.3 says whether the second one would pay.

## 1. RCP, component by component
| component | status | closest work (verified) |
|---|---|---|
| causal affine feedback in purified-output form; each design an SOCP | established | Ben-Tal, Boyd & Nemirovski 2006; Skaf & Boyd 2010; Goulart et al. 2006 |
| Gaussian random field along the path + SCP + percentile objective, plan and feedback jointly | established, with state feedback | Ridderhof & Tsiotras 2022 (JGCD 45(4)) |
| max–min per-pier quantile objective | a variant of the above | |
| risk-optimal policy = output-weighted LQ with constraint-importance weights | known in variance-constrained form | Hsieh, Skelton & Damra 1989 (OCAM 10(4):347–366) |
| robustness to a set or ball of disturbance covariances, built from data | known | Coppens & Patrinos 2021 (IEEE L-CSS 6:1274–1279); Taşkesen et al. 2023 (NeurIPS 36) |
| optimal risk allocation across constraints | known | Pilipovsky & Tsiotras 2021 (IEEE TAES 57(6):3719–3733) |
| **feedback on measured samples of the current field along the path, with the log's scale and misalignment as uncertain constants** | **no counterpart found** | nearest: field estimation from samples without designed gains (Albert, Doostan & Schaub, J. Spacecr. Rockets 62(1)); wind-field feedback gains (Jardin & Bryson 2001) |
| **prescient bound: conditional variance given an information set, bounding every linear policy** | **no counterpart found** | Hadjiyiannis, Goulart & Kuhn 2011 bound causal suboptimality differently |
| ship-specific planning or control at bridges | none combines a calibrated current error, measurement feedback and a clearance quantile | Zhang et al. 2023 (OE 269); Moreno Nadales et al. 2024 (IEEE TCST); Chen et al. 2026 (Appl. Sci.) |

The literature check was done by a subagent. The four citations that decide the positioning (Hsieh et al.,
Coppens & Patrinos, Pilipovsky & Tsiotras, Taşkesen et al.) were re-verified in OpenAlex. The others are
verified in the reference pass (W4).

## 2. Where the advantage comes from
### 2.1 Decomposition in the archived results
| step | what changes | current passable at 1 % failure (GMS D3) | real-error failures (1,920 runs) |
|---|---|---|---|
| V1 → LQG | feedback on the measured current (information) | below 0.40 → 0.53 U | 391 → 101 |
| LQG → POL | risk-optimal instead of H2 feedback, same plan and information (allocation) | 0.53 → 0.73 U | 101 → 31 |
| POL → RCP | plan designed together with the feedback (joint design) | 0.73 → 0.81 U | 31 → 22 |

- The competitors stay at or near LQG's level:
  - CC-LQG, tightening the plan around the fixed H2 feedback: 0.53 U;
  - RH-CE, certainty-equivalent re-planning: 0.53 U;
  - HFB, risk-optimal feedback on the state history (the closest prior class, covariance steering): 0.60 U.
- **Allocation is the largest term.** It gives 0.20 of the 0.28 U gained over LQG, and avoids 70 of the
  79 real-error failures.

### 2.2 Allocation is exactly an output weighting (new analytic check)
Setting: RCP's plan, the same measurements for every policy, and the rudder reserve enforced for every
policy. The table gives the risk-calibrated margin min_i (c0_i − 2σ_i) in metres.

| scene | tracker | LQG | H2, equal weight on all clearance points, rudder weight tuned* | H2, equal weight on the binding points, tuned* | H2 with shadow-price weights | RCP |
|---|---|---|---|---|---|---|
| D3 +0.8 | −12.8 | −1.1† | −0.7 | −0.9 | 1.98 | 1.98 |
| D3 +0.4 | −1.0 | 5.0 | 7.0 | 5.4 | 8.44 | 8.44 |
| D3 −0.3 | 4.8 | 9.1 | 10.1 | 9.4 | 11.99 | 11.99 |
| D2 +0.4 | −3.7 | 1.5 | 2.3 | 2.5 | 4.00 | 4.00 |
| D4 +0.8 | −9.3 | 1.8 | 1.3 | 2.3 | 5.77 | 5.77 |

\* Oracle tuning: the best of 37 rudder-weight scales whose policy keeps the reserve.
† LQG violates the reserve by 7°.

- **The shadow-price-weighted H2 policy equals RCP's** to a relative difference of 5e-4 or less in every
  scene; the item multipliers sum to 1, as the KKT conditions require.
- **The weights are sparse in clearance and dense in actuation.**
  - Only 4–10 of 1,376 hull–pier points carry weight, 56–81 % of it at bridge 1.
  - The rudder reserve binds in 30–70 intervals, 11–44 % of the weight on the approach to bridge 1 and
    54–88 % between the bridges.
  - The reserve's multipliers sum to 2.2–18.8 against 2 for the clearances: in strong currents the design
    is actuation-limited.
- **No fixed weighting recovers this allocation.**
  - Oracle-tuned weightings fall 1.5–3.5 m short of RCP.
  - LQG falls 2.5–4.0 m short.
  - So the SOCP does more than automate the tuning of an LQG: the allocation it finds is not in the family a
    designer would tune.

### 2.3 What limits the margin: the budget (new analytic check, `allocation_duality.py --budget`)
Setting: RCP's plan, measured-current information. The table gives the risk-calibrated margin in metres.
The prescient bound is the best margin any linear feedback on the same measurements could reach, even
knowing all of them in advance.

| scene | tracker | RCP, z_d = 4 | RCP, z_d = 3 (design) | RCP, z_d = 2 | RCP, no reserve | prescient bound |
|---|---|---|---|---|---|---|
| D3 +0.8 | −12.83 | 1.17 | 1.98 | 2.79 | 3.18 | 3.19 |
| D4 +0.8 | −9.27 | 4.87 | 5.77 | 6.60 | 7.12 | 7.12 |
| D3 +0.4 | −0.97 | 7.99 | 8.44 | 8.74 | 8.80 | 8.82 |
| D2 +0.4 | −3.74 | 3.67 | 4.00 | 4.30 | 4.34 | 4.36 |
| D3 −0.3 | 4.79 | 11.82 | 11.99 | 12.00 | 12.00 | 12.03 |

- **With the measured current, causality costs nothing.** Without a reserve, the causal risk-optimal policy
  reaches the prescient bound to within 0.03 m in every scene. A ship that reacts to what it has measured
  does as well as a linear controller that knew every measurement in advance.
  - The contrast with drift-history information is in 2.4.
- **The whole gap between RCP and the information limit is the price of the rudder reserve.**
  - It is 0.04 m upbound, 0.3–0.4 m at 0.4 U and 1.2–1.35 m at 0.8 U.
  - Each unit of z_d costs 0.8–0.9 m at 0.8 U and 0.3–0.45 m at 0.4 U.
- **In the linear model, only two things can raise the margin:**
  - better information, which raises the bound: a calibrated log, or preview of the current at the
    openings;
  - a cheaper actuation reserve, i.e. better allocation of the saturation risk.

  Any reallocation of the reserve is therefore worth at most the gap above (1.35 m or less here), before
  counting the saturation it would cause. That bounds the reviewer's question "why not allocate?".
- **The simulation agrees.** RCP's failures begin where the reserve starts to cost: its 1 % limit is
  0.81 U. Between 0.85 and 0.95 U its failures are contacts, of which 3 of 9, 9 of 19 and 4 of 31 occur with
  the rudder at its stop.

### 2.4 Drift history versus measured current: same information, different timing (`--history`)
Setting: RCP's plan and the same risk objective. The drift history is the purified position, heading, sway
and yaw-rate history, i.e. the information of covariance steering on the state (HFB, the closest prior
class). Each cell gives the margin in metres as: with the reserve (z_d = 3) / no reserve / prescient bound.

| scene | measured current | drift history |
|---|---|---|
| D3 +0.8 | 1.98 / 3.18 / 3.19 | 0.48 / 2.02 / 3.04 |
| D4 +0.8 | 5.77 / 7.12 / 7.12 | 4.67 / 6.06 / 6.98 |
| D3 +0.4 | 8.44 / 8.80 / 8.82 | 7.46 / 8.02 / 8.74 |

- **Same information.** The history's bound is within 0.08–0.15 m of the measured current's (as F8 found).
- **Different timing.**
  - Even with unlimited rudder, history feedback stays 0.7–1.0 m below its bound. Measured-current
    feedback stays within 0.02 m of its own.
  - The drift reveals the current only after the current has moved the ship; the current sensor reveals it
    where it is met.
- **With the reserve,** the measured current is 1.0–1.5 m ahead on the same plan.
- **This is the quantitative form of the original contribution.** Feedback on measured samples of the
  current field is the information channel that makes causal anticipation free. Covariance steering on the
  state history cannot have this property, whatever its objective.

## 4. Improvements considered, and the verdict
| candidate | what it would fix | novelty in control terms | expected value | cost | verdict |
|---|---|---|---|---|---|
| design robust to a set of calibrated error covariances (coherent vs between-bridge rotation) | dependence on the coherence the model assumes (F17); stated risk on real errors | routine (Coppens & Patrinos 2021; Taşkesen et al. 2023); the convex hull reduces to its vertices | uncertain: may reduce real-error failures below 22, may cost envelope | implementation, local pilot, server run | future work |
| optimal allocation of the rudder reserve (passage-level saturation risk) | the only gap to the information limit (2.3) | known (Pilipovsky & Tsiotras 2021) | at most 1.2–1.35 m at 0.8 U, minus the saturation it causes; needs simulation | implementation, server run | future work, with its bound quantified |
| adaptive anticipation (identify the error's coherence online) | the root of the real-error weakness (Theorem 1: an anticipation error) | moderate | uncertain; breaks the closed-form risk | large | future work |
| preview from bridge-mounted current meters | raises the information limit itself | new as an information set for ship passage | computable in closed form with Proposition 2 | small analytically | future work; optionally one sentence with a computed number |
| plan-to-learn (manoeuvres that make the log bias observable) | log misalignment (F15) | moderate | low; practice already calibrates logs | medium | future work |

**My judgment.** None of these is needed for a strong method paper.
- **Theorem 1 and Propositions 2–3 already answer what each extension would address.** Each extension would
  add a known technique to a different part of the design. The theory instead tells exactly what that part
  is worth:
  - the reserve: 1.35 m or less;
  - information: the bound;
  - anticipation: the real-error results.
- **That is a stronger methodological statement than one more optimiser,** and it stays within one direction.
- **If, after the paper is written, a further competitive gain is wanted:** the reserve allocation is the
  extension with a known ceiling and the most direct effect on the operating envelope.

## 5. Necessary for a strong method paper versus future work
**Necessary.** All of it is local and analytic; no server runs.
1. **Theorem 1 (anticipate and allocate), Proposition 2 (information limit), Proposition 3 (margin
   budget):**
   - proofs (each short);
   - numerical verification on all feasible benchmark scenes of both hulls and on the envelope sweep,
     extending `allocation_duality.py`.
   - Two figures:
     - where RCP spends its correction (shadow prices along the passage);
     - the margin budget against current (the reserve's cost growing toward the envelope's edge).
2. **The ablation against tuned weightings** (2.2): it shows the SOCP finds an allocation a designer would
   not.
3. **Positioning that credits every borrowed component** (section 1). The paper claims:
   - the measured-field information channel;
   - the structure result for the quantile objective and its consequences;
   - the bound and the budget.
4. **The existing evidence presented as tests of what the theory predicts:**
   - allocation → the gain over LQG, CC-LQG and RH-CE;
   - information timing → HFB's shortfall and the between-bridge hazard;
   - information limit → the go/no-go test;
   - sensor bias → the misalignment hazard and tolerance;
   - reserve → where the envelope ends.
5. **If it fits in a session: O1,** the certification of the coherent design with the between-bridge model on
   the real-error configurations (about 30–60 minutes of local computation). It makes the stated risk honest
   on real data, which is the method's name.

**Future work:** the five extensions of section 4, and nonlinear (saturation-aware) dispersion, wind, waves,
bank effects, traffic, more hulls and sites, and physical trials.

## 6. Plan
- **Session A:**
  - extend the analytic checks to all benchmark and envelope scenes (both hulls);
  - write the statements and proofs of Theorem 1 and Propositions 2–3 (into paper section 5);
  - make the two figures.
- **Session B:** O1 (re-plan the 192 real-error configurations locally and certify).
- **Then W2–W5 as planned,** with the method section built around Theorem 1 and Propositions 2–3, and the
  results ordered as tests of the theory.
- **No server time.** The total moves by about two sessions over the previous plan.

## 3. The deeper methodological insight: three results that carry the method
**Theorem 1 (anticipate and allocate).** At its optimum, the risk-calibrated policy is the minimiser of an
output-weighted H2 problem:
- weights w_i = z λ_i / (2σ_i*) on the clearance points;
- weights ω_k = z_d μ_k / (2σ_dk*) on the rudder;
- λ and μ are the multipliers of the binding clearances and of the binding reserve (proof: the KKT
  conditions plus convexity).

In innovation form the weighted problem separates by measurement innovation, i.e. by the part of each
current sample not predicted by earlier ones. Each innovation is answered by the weighted least-squares
cancellation, over the rudder that follows it, of that innovation's predicted effect on the binding
clearances and the rudder.
- **Anticipation.** An innovation's predicted effect is its covariance with the current-driven deviation at
  each pier. It depends only on the error model and the sensors.
- **Allocation.** The weights depend only on the plan, the dynamics and the risk level.

Consequences, each matching a result we have:
- **LQG** has the same anticipation but the wrong (uniform) allocation. That gap is the whole risk-optimal
  gain (section 2).
- **CC-LQG** changes the plan's mean, not the allocation, so tightening cannot substitute for it (F4).
- **HFB** has the allocation but late information: the drift reveals the error only after the error has
  moved the ship (F8).
- **The real-error weaknesses** (F14, F17) are anticipation errors, in the coherence the model assumes. They
  are not allocation errors.

Positioning: this extends Hsieh, Skelton & Damra (1989) from output-variance constraints to the max–min
quantile objective with measured-field preview, and uses the separation for diagnosis. The equivalence is
not claimed as new; its consequences for this problem are.

**Proposition 2 (information limit).** This is the prescient bound we already have: σ_i² ≥ κ_i =
Var(clearance_i | all measurements), for every linear policy, causal or not. In innovation form it is the
part of each deviation that no innovation explains.

**Proposition 3 (margin budget).** On a given plan:

  tracker alone ≤ RCP(z_d) ≤ RCP(no reserve) ≤ prescient bound,

and dt*/dz_d = −Σ_k μ_k σ_dk* (envelope theorem). Whether the reserve or the information limits a passage
therefore follows from quantities the design already computes.

Measured, on five scenes:
- With the measured current the third inequality is tight to 0.03 m: causal equals clairvoyant.
- With the drift history it is 0.7–1.0 m slack.
- The middle gap, RCP(z_d) to RCP(no reserve), is the reserve's price: 0–1.35 m. That says what would move the limit: a larger
or better-allocated reserve, or better or earlier information such as a calibrated log or bridge-mounted
current meters.

**Together.** A design method (SOCP / SCP) whose solution structure is known (Theorem 1), whose optimality
gap is bounded (Proposition 2), and whose limits are diagnosed before any simulation (Proposition 3). This is
the methodological contribution, and it rests on the original part, the measured-field information channel.
