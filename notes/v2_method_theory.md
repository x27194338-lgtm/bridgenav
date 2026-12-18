# Theory of the risk-calibrated passage policy: statements, proofs, verification, and what survived

*2026-12-18.*
- *Supersedes the theory sketch in `notes/v2_method_assessment.md` section 3, where they differ.*
- *Scripts:*
  - *`experiments/v2/method_theory.py` (bounds, budgets, controls, allocation; JSON in `results/v2_local/theory/`);*
  - *`experiments/v2/allocation_duality.py` (first version of the allocation check).*
- *The user asked for every claim to be challenged before it is treated as established. Section 5 records
  which claims survived, which were corrected, and which were refuted.*

## 1. Setting (the linear-Gaussian closed loop on a fixed plan)
**Error and measurements.**
- W' ~ N(0, Σ) stacks the current-error samples along the plan (two per station) and the log bias (b, ε).
- The measurements are y = H W' + ν, with ν ~ N(0, N_v) independent.
- Rows are ordered by the interval τ_r = st_r + lag from which they may be used (non-decreasing).
- Causal policies: 𝓛 = {L ∈ R^{N×m} : L_kr = 0 if k < τ_r}. The feed-forward v = L y is added to the TV-LQR
  tracker.

**Outputs.**
- Clearance item i: δc_i = a_i W' + β_i v + ε_i, with ε_i ~ N(0, s_i²) the position and heading noise
  through the tracker. k_i = max{k : β_ik ≠ 0} is the last interval that still affects item i.
- Rudder in interval k: δd_k = u_k W' + Γ_k v + ζ_k.

**Risk margin and design.**
- The risk margin is m(L) = min_i (c0_i − z σ_i(L)), with z = 2.
- The design problem is (P): max m(L) − ρ‖LR‖² over L ∈ 𝓛, subject to the rudder reserve
  |δ0_k| + z_d σ_dk(L) ≤ δ_max (z_d = 3, δ_max = 35°).
- m*(z_d) denotes the optimum with the reserve, and m*(∞) the optimum without it.

**Innovations.**
- C_y = H Σ H' + N_v = R R', with R lower-triangular in availability order.
- e = R⁻¹ y ~ N(0, I); for every p, e_{1:p} and y_{1:p} span the same space.
- ã_i = Cov(a_i W', e) and ũ_k = Cov(u_k W', e).
- M = L R. Because R is lower-triangular, L ∈ 𝓛 if and only if M ∈ 𝓛.

**Lemma 1 (variance in innovation form).**
- σ_i²(L) = ‖ã_i + β_i M‖² + κ_i^∞, with κ_i^∞ = Var(a_i W' | y) + s_i² = Var(a_i W') − ‖ã_i‖² + s_i².
- Likewise σ_dk² = ‖ũ_k + Γ_k M‖² + κ_dk^∞.
- *Proof.* δc_i − ε_i = a_i W' + β_i M e. Expanding the variance gives
  Var(a_i W') + 2 ã_i M'β_i' + ‖β_i M‖², which rearranges to the stated form. Var(a_i W' | y) =
  Var(a_i W') − ‖ã_i‖², because e whitens y. ∎

## 2. Results
**Proposition 1 (structure of the risk-calibrated policy; the variance form is Hsieh, Skelton & Damra 1989).**
Assume (P) is strictly feasible. Then there are multipliers λ in the simplex over the items and μ ≥ 0 over
the intervals such that the optimal M* is the unique minimiser, over causal M, of

  J(M) = Σ_i w_i ‖ã_i + β_i M‖² + Σ_k ω_k ‖ũ_k + Γ_k M‖² + ρ‖M‖²,
  with w_i = z λ_i / (2σ_i*) and ω_k = z_d μ_k / (2σ_dk*).

J separates over the columns of M. The response to innovation e_r is the weighted least-squares cancellation,
by the feed-forward in intervals k ≥ τ_r, of the innovation's predicted effects: ã_ir on each clearance and
ũ_kr on each rudder interval.

*Proof.*
- By Lemma 1, (P) is a second-order cone program in (M, t). Slater's condition gives strong duality and
  KKT points.
- Stationarity in t gives Σ_i u_i = z for the cone multipliers u_i, hence λ_i = u_i / z.
- Stationarity in M reads 2ρM* + Σ_i u_i ∇σ_i + Σ_k u'_k ∇σ_dk = 0, with
  ∇σ_i = β_i'(ã_i + β_i M)/σ_i.
- This is ∇J(M*) = 0 for the stated weights. J is strictly convex, so M* is its unique minimiser.
- Separability follows because each squared norm is a sum over columns, and causality restricts each column
  separately. ∎

**Proposition 2 (anticipative bound, causal-information bound, timing variance).**
Let p_i = #{r : τ_r ≤ k_i}, the number of rows that some interval still affecting item i can use. Then for
every L ∈ 𝓛, with or without the reserve:

  σ_i²(L) ≥ κ_i^c = Var(a_i W' | y_{1:p_i}) + s_i² ≥ κ_i^∞,
  κ_i^c − κ_i^∞ = Σ_{r > p_i} ã_ir²   (the timing variance).

The timing variance is the predictive content, about item i, of the innovations that arrive after the last
interval that could still act on it.

*Proof.*
- By Lemma 1, σ_i² − κ_i^∞ = Σ_r (ã_ir + β_i M_{:,r})².
- For r > p_i we have τ_r > k_i. Every term β_ik M_kr then vanishes: either k < τ_r, so M_kr = 0, or
  k ≥ τ_r > k_i, so β_ik = 0. That column therefore contributes exactly ã_ir².
- The columns r ≤ p_i contribute at least zero.
- The conditional-variance identity holds because e_{1:p_i} whitens y_{1:p_i}. ∎

**Corollary (margin budget).** Write B^c = min_i (c0_i − z √κ_i^c) and B^∞ = min_i (c0_i − z √κ_i^∞). Then

  m*(z_d) ≤ m*(∞) ≤ B^c ≤ B^∞.

The three gaps are:
- **actuation** A = m*(∞) − m*(z_d);
- **structure** S = B^c − m*(∞): one causal policy must serve all items, plus the regularisation and the
  item selection;
- **timing** T = B^∞ − B^c.

B^∞ is the anticipative (wait-and-see) bound of the clearance-quantile problem. B^c removes from it exactly
the information that arrives too late.

**Proposition 3 (single-item attainability).** Suppose that for each r ≤ p_i some k ∈ [τ_r, k_i] has
β_ik ≠ 0. Then, as ρ → 0 and without the reserve, inf over L ∈ 𝓛 of σ_i²(L) equals κ_i^c.
- *Proof.* Put M_kr = −ã_ir / β_ik at one such k for each r ≤ p_i, and zero elsewhere. ∎
- Joint attainability for all items at once is not guaranteed; S measures the shortfall.

## 3. Verification

### 3.1 Proposition 1
- The SOCP solution and the multiplier-weighted least-squares solution agree to a relative difference of
  5e-4 or less in every scene checked. The item multipliers sum to 1.
- Scene tables: section 4.

### 3.2 Proposition 2 and the budget
The scene tables are in section 4.

Hardest scene, D3 +0.8 (margins in metres):

| information | m*(z_d=3) | m*(∞) | B^c | B^∞ | A | S | T |
|---|---|---|---|---|---|---|---|
| measured current | 1.98 | 3.18 | 3.18 | 3.19 | 1.20 | 0.00 | 0.01 |
| drift history (model-error floor ×3, as in the designs) | 0.48 | 2.02 | 2.02 | 3.04 | 1.54 | 0.00 | 1.02 |
| drift history, no floor (bounds only) | | | 3.30 | 3.51 | | | 0.21 |

## 4. Results across scenes
**Coverage.** The 20 feasible GMS scenes:
- the benchmark: D = 2, 3, 4 L at −0.3 / 0 / +0.4 / +0.8 U;
- the envelope sweep: D3 at 0.5–0.95 U;
- the width sweep at D3 +0.8: 3.5, 4.5 and 5 B.

Two scenes have no RCP plan (D2 +0.8, and D3 +0.8 at 3 B), as in F16. Full tables:
`results/v2_local/theory/gms_summary.md`, produced by `method_theory.py --summary`.

The tanker scenes were started but stopped: they loaded the user's machine to 100 % CPU. They go into the
paper-figure script (W2), on the server or at a quiet time.

**Budget (margins in m; ranges over the 20 scenes).**

| | measured current | drift history (floor ×3) |
|---|---|---|
| timing T = B − B^c | 0.00–0.04 | 0.32–1.08 |
| structure S = B^c − m*(∞) | 0.00 | 0.00 |
| actuation A = m*(∞) − m*(z_d) | 0.00 (still water) to 1.49 (0.95 U) | 0.06–2.03 |

- Without the floor, the history's B^c exceeds the measured current's in all 20 scenes, by 0.10–0.41 m.
- Its timing loss is then 0.19–0.52 m. The largest values occur in the opposing current (−0.3 U).

**Floor crossover.** Where the history's B^c equals the current's:
- ×0.38–0.73 in currents, i.e. a model error of about 0.2–0.35 m in position and 0.2–0.35° in heading;
- ×1.07–1.75 in still water.

**Allocation.**
- The SOCP and the multiplier-weighted H2 solution agree to a relative difference of 7.3e-4 or less in all
  20 scenes.
- The weights sit on 1–10 binding clearance points, and on the rudder reserve in 1–10 intervals in still
  water and 56–71 at ≥ 0.4 U.
- The reserve's multipliers sum to 0.1–21.8, against 2 for the clearances.
- Shortfall of the best designer weighting (oracle-tuned, 1 or 3 parameters, all or binding items):

  | current | shortfall |
  |---|---|
  | still water | 0.19–0.31 m |
  | −0.3 and +0.4 U | 0.59–1.60 m |
  | 0.5–0.7 U | 1.35–1.89 m |
  | 0.8–0.95 U | 2.05–2.69 m |

- LQG falls 0.9–4.1 m short, and from 0.5 U upward it violates the reserve (+0.6° to +10.5°).

**Timing loss against the error's correlation length.**
- With the floor, the history's T peaks for field lengths of 56–224 m and for between-bridge rotations of
  100–200 m. It falls for shorter and for longer lengths, to 0.05–0.26 m for a global rotation.
- The measured current's T stays ≤ 0.04 m for the calibrated short-range field. It grows to 0.1–0.3 m only
  for strongly coherent errors (rotations correlated over 400 m or more, or global): later measurements
  still sharpen the estimate of a coherent error.
- For a purely global rotation the two channels lose about the same (current 0.07–0.21 m, history with
  floor 0.05–0.26 m).
- In still water a rotation of the flow has no effect, so its T is zero.

## 5. Critical assessment
Each result proposed earlier on 2026-12-18 (`v2_method_assessment.md`) was challenged before being
accepted. Three kinds of challenge were used:
- a proper decomposition that separates timing from actuation;
- noise and confound controls, a scaling test, and fairer baselines;
- the nonlinear simulation, plus two prior-art checks. The decisive citations were re-verified in OpenAlex.

### 5.1 Claim by claim
| claim (morning version) | challenge | verdict |
|---|---|---|
| RCP's feedback is an H2 feedback weighted by shadow prices | numerical equivalence in every scene; prior art | **holds, but known** in variance form (Hsieh, Skelton & Damra 1989): cite, don't claim |
| no fixed weighting reproduces it | designer families (equal weights on all items or on the binding items; 1 or 3 parameters), tuned by an oracle with grid search plus Nelder–Mead within the reserve | **holds, and grows with the current**: 0.2–0.3 m short in still water, 0.6–1.6 m at −0.3 and +0.4 U, 2.0–2.7 m at 0.8–0.95 U (20 scenes) |
| with the measured current, causal = clairvoyant | the margin budget now separates timing T and structure S from actuation A | **holds** in all 20 scenes: T ≤ 0.04 m, S = 0.00. Known in principle: feedforward of a disturbance measured before it acts (Desborough & Harris 1993) |
| the rudder reserve is the only remaining gap | budget | **holds**: A from 0 (still water) to 1.5 m (0.95 U) |
| the drift history has the same information, different timing | floor sweep (noise control); tuning record of the nonlinear simulation | **corrected** (5.2) |
| the history's timing gap grows as the error's correlation length shrinks (ℓ/d law) | field length ×0.25–16; between-bridge rotation 25–800 m and global | **refuted**: non-monotonic, peaking at ℓ ≈ 100–200 m (the bridge spacing); 0.25 m for a global rotation |
| the timing decomposition is new theory | prior art | **no**: Kailath's innovations identity; Harris's minimum-variance dead-time bound (stationary) and its feedforward extension (Desborough & Harris); the perfect-information relaxation (Madansky 1960; Brown, Smith & Sun 2010). Ours is the nonstationary, field-valued instance |

### 5.2 Can the performance gaps be attributed to information timing?
**RCP vs LQG, CC-LQG and RH-CE: no.** These have the same information and the same timing. The gap is
allocation (Proposition 1, verified) plus the joint plan. This is the largest part of RCP's advantage:
- 0.53 → 0.73 U at 1 % with the risk-optimal feedback on the same V1 plan (POL);
- real errors 101 → 31.

**RCP vs the history designs: only partly, and through model error.**
- *Linear model, with the model-error floor that history designs need:* their shortfall is timing
  (T = 0.3–1.1 m) plus a larger reserve cost, with S = 0.
- *The floor sweep shows the timing loss is caused by model error:*
  - With exact purification, the drift history carries more information than the measured current (its
    B^c is 0.1–0.4 m higher in all 20 scenes) and loses only 0.2–0.5 m to timing.
  - The crossover lies at a floor of ×0.4–0.7 of the floor unit in currents (×1.1–1.75 in still
    water), i.e. a model error of about 0.2–0.35 m and 0.2–0.35°.
  - The nonlinear simulation needs a larger allowance: the tuning record has floor 0 at 16/120 failures,
    floor 1 at 7/120, floor 3 at 5/120.
- *The nonlinear simulation, same plan* (RCP vs HIST-RCP, 24 benchmark scenes, model-consistent errors):
  - median difference in 5 % clearance 0.21 m; RCP ahead in 15 of 24 scenes;
  - the linear model predicted 1.09 m, and the predicted and simulated differences correlate at only 0.22;
  - envelope: almost equal at 5 % (0.83 vs 0.82 U), but RCP is clearly better at 1 % (0.81 vs 0.65 U);
  - real survey errors: 22 vs 100 failures; synthetic between-bridge truth: 13 vs 24.
- **Conclusion:** the measured current is not more informative. Its information does not depend on the
  dynamics model, and so does not lose time to model error. That matters in the failure tail and when the
  error changes between the bridges, where the history's timing loss peaks (ℓ ≈ 100–200 m). The price is
  the log bias, to which the history is immune (F6, F15). The two channels are complementary, which is
  what FUS-RCP exploits, with the real-error caveat (F7).

**RCP's own limit: actuation.** Without the reserve, RCP reaches its information bound. In simulation,
its failures beyond the 1 % envelope edge occur with the rudder at the stop in a third of cases
(0.85–0.95 U).

### 5.3 Does the theory go beyond the control literature?
**As mathematics, no.** Proposition 1 is Hsieh et al. (1989) for a quantile objective. Proposition 2 is
the innovations identity behind minimum-variance bounds, and the anticipative bound is the standard
perfect-information relaxation. The SOCP is Skaf & Boyd (2010).

**As an analysis of this method and problem, yes.** Four things are new here:
1. the field-valued, nonstationary instance for a vehicle that samples a static current along its path,
   with closed-form bounds for clearance quantiles, computed alongside the design;
2. three quantitative properties of RCP:
   - its advantage is allocation, growing with the current;
   - with the measured current it loses nothing to timing;
   - the rudder reserve is its only remaining gap;
3. the model-error threshold below which inferring the current from the drift would compete with a current
   sensor;
4. the non-monotonic dependence of the history's timing loss on the error's correlation length, peaking at
   the bridge spacing. This is consistent with history designs failing at the second bridge on real errors
   (post hoc).

**Paper framing.** The "Structure and limits of the policy" subsection states Propositions 1–2 with their
sources (now in `paper/sections/05_method.tex`, proofs in the appendix). Novelty is claimed for:
- the method: the formulation and the measured-field information channel, which has no counterpart;
- the quantitative consequences above.

It is not claimed for the identities.

### 5.4 What changes in the claims
Removed:
- "information-timing theory" as new theory;
- "same information, different timing";
- the ℓ/d law.

Added:
- the allocation result with its growth in current;
- the margin budget (RCP reaches its information bound; the reserve is the gap);
- the channel comparison, as model-dependence plus complementarity.


## Tanker check (2026-12-18, afternoon)

`experiments/v2/method_theory.py --no-tune` on the 12 KVLCC2 benchmark scenes (summary in
`manuscript/evidence/method_theory_kvlcc2.md`, findings F22). The structure found for the GMS holds:
- the cone program equals the weighted-H2 policy (relative difference ≤ 6.9e-4);
- with the measured current the timing gap is ≤ 0.01 m and the structure gap 0.00, so the reserve is the only
  gap; it is larger for the slow tanker (up to 2.04 m at 0.8 U against 1.49 m for the GMS);
- the reserve multipliers sum to up to 16 times the clearance multipliers (GMS 7.3);
- the drift history with the HFB allowance loses 0.29–0.98 m to timing, and would win below ×0.55–1.29 of the
  allowance unit in currents.
The designer-weighting oracle was skipped (about 40 min per tanker scene); the allocation claim against hand
tuning therefore rests on the 20 GMS scenes.
