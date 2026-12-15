# Independent review: certificate validity and baseline strength (2026-12-15)

Scope: (1) can the benchmark and baselines establish the contribution, in particular against strong
current-aware receding-horizon (RH) planners; (2) is the "feasibility certificate" mathematically
valid, and are verified feasibility, solver failure and proven infeasibility distinguished.
Code changes referenced here are in `src/bridgenav/{certify,bounds,sdist,rh,experiment}.py`.

---------------------------------------------------------------------------------------------------
## 1. The certificate before this review: what was not valid

| # | Finding | Consequence | Fix |
|---|---------|-------------|-----|
| C1 | `PassagePlanner.verify()` measured clearance on the NLP's own states, linearly interpolated (5 poses/interval). No re-simulation of the dynamics, piers only (no banks), no bound between samples. | The "verified" margin was a geometric check of the optimiser's output, not of a trajectory of the ship model. | `certify.py`: the plan with its TV-LQR feedback (10 Hz, command clipped to the 20 deg planning limit, rate-limited steering gear) is simulated in the exact model (RK4, 0.05 s; error estimate from a 0.025 s run); signed distance to every obstacle at the samples with local 10x refinement near the minimum; continuous-time bound min sd >= (sd_i + sd_i+1 - Lam dt)/2 with Lam >= speed of the fastest hull point; bank/land clearance; rudder and rate limits. The open-loop replay of the rudder schedule (DOP853, 1e-9) is kept as a diagnostic (see below). |
| C2 | Footprint = pentagon with a triangular bow (15 % of L). A full inland/tanker bow lies OUTSIDE that triangle near the shoulders. | Clearance optimistic by up to ~1-2 m near the bow; a "certificate" for a smaller ship. | Default footprint = L x B rectangle (circumscribes any hull of length L and beam B) in planner, certificate, bound and closed loop. |
| C3 | Maps/tables used the NLP margin m (stage 1). A negative m, or an IPOPT failure, was plotted as a (negative) margin. | Read as "infeasible", although a local NLP cannot prove infeasibility. | Four outcome classes (below); undetermined cases are grey in the maps. |
| C4 | No upper bound on the achievable clearance existed. | No statement "no safe passage exists" was possible, and the optimality of the local solution was unknown. | `bounds.py`: conservative dynamic programming over a kinematic relaxation gives m_hi >= m*; m_hi < 0 is a proof of infeasibility under Assumption A. |
| C5 | The closed-loop "scenario-approach certificate" eps = 1 - beta^(1/N). | Misnamed: the plan is not designed from the samples; for a fixed controller evaluated on N fresh i.i.d. runs the exact statement is the binomial (Clopper-Pearson) bound, which coincides with that formula only for zero failures. | `aggregate.py`: Wilson interval + exact one-sided Clopper-Pearson 95 % bound for any number of contacts; stated as conditional on the assumed perturbation model. |
| C6 | The executed (stage-2) plan relaxes the margin to m >= m* - 0.5 m. | The deployed plan's clearance differs from the navigability margin. | Both trajectories are certified and reported separately (`cert1`, `cert2`). |
| C7 | Current-blind plans were scored by their own predicted margin. | Over-optimistic. | Every method's plan is certified in the TRUE (nominal) current; e.g. the smoke-case blind plan predicts +16.8 m but its open-loop replay in the true current gives -17.7 m (collision). |

### Smoke-case numbers (GMS, D = 3 L, offset 0.5 L, opening 5 B, 1.5 m/s downbound, 15 deg oblique)
NLP margin 15.64 m; open-loop replay of the max-margin plan: sampled clearance 15.62 m, plan-to-model
drift 2 mm, continuous-time lower bound 15.57 m after local refinement (0.5 m Lipschitz correction
without it); with the TV-LQR feedback (the certificate) the executable plan is certified at 15.2 m
(spatial deviation from the plan 0.2 m, from the steering-gear lag). Outer bound m_hi = 19.37 m.
Hence the exact max-min clearance satisfies 15.57 <= m* <= 19.37 m.

---------------------------------------------------------------------------------------------------
## 2. What is now proven, and under which assumptions

Planning problem P (definition used everywhere): trajectories of the 3-DOF model (MMG or Abkowitz) in
the nominal current with |delta| <= 20 deg (planning reserve; physical limit 35 deg), rudder rate
<= limit, monotone progress of the reference point P (x_p ahead of midship) along the path,
heading within 60 deg of the path direction, no bank contact; objective m* = sup over trajectories
of min over time of the signed distance between the L x B footprint and the obstacles.

* **Lower bound (constructive, rigorous up to the reported integration error).** The certificate
  simulates the deployed controller (planned feed-forward + TV-LQR, command clipped to 20 deg,
  rate-limited steering gear) in the exact model. The rudder signal it produces is an admissible
  input, so a positive clearance m_lo proves m* >= m_lo, exactly as an open-loop input would; it
  also certifies what is actually deployed. Validity requires only the model and the numerical
  integration accuracy (estimated by a second run with half the step; < 1 mm on the synthetic case).
  Why not the open-loop replay of the rudder schedule: on long passages in strong shear the
  open-loop ship dynamics are unstable. St. Louis, 2020 survey, upbound (2,300 s passage): the
  replay of a plan with 73.7 m planned clearance drifts 0.7-1.5 km and turns around (integrations
  at 1e-7 and 1e-9 already differ by 13-185 m), whereas the same plan with feedback passes at
  73.1 m. The replay is reported as a diagnostic of the plan's own prediction (`cert2_open`,
  `cert_true_open`).
* **Upper bound (rigorous under Assumption A).** Assumption A: for every admissible rudder input,
  the speed of P through water lies in [U_lo, U_hi], its drift angle |beta_P| <= beta_bar, and
  |r| <= r_bar. The constants come from a battery of extreme manoeuvres of the model (turning circles, zig-zags, 60 random/bang-bang sequences in still water, 40 random manoeuvres inside the scenario's current field and 10 complete path-following transits of the scenario), inflated by safety factors
  (r x1.05, beta x1.25, U_lo x0.95, U_hi x1.05); GMS (20 deg): x_p = 0.37 L, r_bar = 0.84 deg/s,
  beta_bar = 5.2 deg, U in [1.61, 2.83] m/s. Under A, every admissible trajectory is a trajectory of
  the kinematic relaxation R (P moves with speed U in direction psi + beta plus the current; heading
  rate bounded; U, beta, r free at every instant). The DP over (s, n, psi) cells is an
  over-approximation of R by construction (interval enclosures, outward rounding, cell-wise upper
  bounds of the exact signed distance), hence m* <= m_hi. Assumption A is CHECKED on every
  re-simulated trajectory of every method (`envelope_violation` flag); a violation falsifies A for
  that case and is reported.
* **Not covered (model scope).** Hydrodynamic model error, bank/pier suction, squat, wind, current
  uncertainty (Monte Carlo instead), accuracy of the charted geometry.

Outcome classes (per case, joint planner + bound):

| Class | Meaning | Mathematical status |
|---|---|---|
| CERTIFIED | m_lo > 0 | proof of feasibility |
| PROVEN_INFEASIBLE | m_hi < 0 | proof of infeasibility under A |
| NO_CERTIFICATE | NLP converged, trajectory not certified, m_hi >= 0 | undetermined (statement about the algorithm) |
| SOLVER_FAILURE | no start converged, m_hi >= 0 | undetermined (statement about the algorithm) |

Consistency checks written per case: `bound_violation` (some admissible trajectory beats m_hi; must
never happen) and `envelope_violation` (Assumption A falsified on a trajectory).

### Implementation notes for the outer bound
* Current field inside a stage: the box of (c_t, c_n) over every point the CG can reach during the
  stage is the min/max of the field sampled on a 5 m x 2 m grid over that region (sliding min/max
  filters), widened by the local gradient bound times the half grid diagonal. An earlier version
  used a global Lipschitz constant times the reach radius; on the measured St. Louis field (steep
  lateral shear near the banks) this fed back into the lateral reach and never closed.
* Cells whose enclosure does not close, or that lie where the path coordinates are not valid
  (1 - kappa n <= 0.05), get the whole domain as successor set (valid, loose); the fraction is
  reported (`giveup_frac`, `giveup_mean`). The bound is never computed from unclosed enclosures.
* Poses farther than 30 m from every obstacle get clearance +inf (a valid upper bound): m_hi = inf
  means "no information above 30 m", e.g. St. Louis, where m_lo = 74 m.

### Tightness of the outer bound (honest assessment)
The relaxation drops yaw inertia (r may switch sign instantly). Where the passage requires an S-turn
over a short distance, this is loose. Examples (GMS, opening 4 B, D = 1.5 L, offset 1 L):
still water -> CERTIFIED, m_lo = 4.2 m (a diagonal crossing of both openings at ~36 deg);
with 2 m/s downbound current, 15 deg oblique -> all starts converge to -7.7 m, no certificate,
m_hi = +7.9 m -> UNDETERMINED. The grid inflation (~0.9 m at dn = 1 m, dpsi = 0.5 deg) also hides
overlaps smaller than ~1 m (an opening of 0.9 B is not proven infeasible; 0.5 B is). Upbound
against strong currents the relaxation is weakest (ground speed small, so the freedom to fly at
the minimum turning speed buys much lateral motion per metre of progress): D = 1.5 L, offset 1 L,
2 m/s upbound gives m_hi = 14.6 m with 79 % of cells given up. At St. Louis (wide spans, measured
shear) the bound is uninformative (m_hi = inf, ~30 % give-up); the real-case outcomes rest on the
certificates. Consequences
for the paper: (i) "navigability limits" must be stated as certified-safe regions plus the
undetermined band, not as sharp infeasibility boundaries; (ii) a tighter relaxation including yaw
inertia (state (n, psi, r) with bounded yaw acceleration), applied only to undetermined cases, is
the natural extension (not implemented).

---------------------------------------------------------------------------------------------------
## 3. Baselines: can they establish the contribution?

### 3.1 Problems with the previous design
* **Confound.** OURS (plan once + TV-LQR) was compared with RH-2L/4L (replanning). Any difference
  mixed the look-ahead with the feedback architecture; in the smoke test RH-4L already had a larger
  Monte Carlo clearance than OURS (replanning rejects current perturbations), so "OURS beats RH"
  could not be attributed to the horizon.
* **Horizon range too short.** 2-4 L corresponds to 75-150 s for the GMS; published ship NMPC uses
  minutes. A reviewer would call 2-4 L a straw man.
* **Terminal set.** Every RH window used a 45 deg terminal heading tolerance, including the window
  that ends at the passage end (OURS uses 15 deg there).
* **Failures not logged.** A failed replanning silently kept the old plan.

### 3.2 New design (all methods share model, nominal current, hull, rudder reserve, tracker)
| Method | Look-ahead | Replanning | Current model | Isolates |
|---|---|---|---|---|
| CL-ILOS | - (path through opening centres) | - | none | practice-like autopilot |
| OURS | full passage | no (plan once, certified) | yes | offline certificate + TV-LQR |
| OURS-LOS | full passage | no | yes | feed-forward ablation |
| BLIND | full passage | no | no | current awareness (plan once) |
| BLIND-RH | full passage | every 1.5 L | no | current awareness with feedback |
| OURS-RH | full passage (shrinking) | every 1.5 L | yes | reference for the horizon study |
| RH-2L/4L/8L | 2/4/8 L | every 1.5 L | yes | effect of the look-ahead only |

RH strength: identical NLP with exact hull and swept separation, exact nominal current field,
warm start from the shifted previous plan + two geometric starts (best kept), openings within reach
of the bow beyond the window included, the same 15 deg terminal heading set as the full planner for
every window (a 30 deg set let a 4 L window at St. Louis end heading towards a bank that narrows
beyond the horizon; all later windows were then infeasible against the 5 m bank margin - a genuine
myopic dead end), a small guide-line tracking term in the stage-2 (minimum-effort) solve (without
it, obstacle-free windows let the ship drift 150 m off the sailing line until the next bridge was
unreachable: 31 of 39 replans failed at St. Louis; with it, 22/22 succeed and RH-4L passes with
12 m against 74 m for the full-horizon plan), replanning whenever the plan is about to run out, ILOS path following as fallback
when no plan covers the ship, logged solver status/predicted margin/fallbacks per replan. This
is a stronger RH than published ship NMPC baselines (point/ellipse models, uniform currents). The
only handicap is the look-ahead, by design.

### 3.3 What the experiments can and cannot establish
* **Horizon effect (H4)**: RH-kL vs OURS-RH differ ONLY in the look-ahead. Prediction: degradation
  when kL < D + ~L (the second opening enters the window too late). The `warning_dist_to_bridge1`
  metric (distance before bridge 1 at which the RH first predicts a negative margin) quantifies
  late detection.
* **If RH-8L performs like OURS-RH** (likely for D <= 4 L), the contribution is NOT "beating NMPC".
  It is (a) an a-priori certificate / proof of infeasibility before committing (RH gives neither and
  detects problems late), (b) the minimum look-ahead as a function of D/L, and (c) certified
  navigability maps versus design standards. The paper should be framed this way.
* **Current awareness (H1)**: BLIND vs OURS (plan once) and BLIND-RH vs OURS-RH (replanning).
  If BLIND-RH closes most of the gap, the claim must be restricted to plan-once/certification use.
* **Coupling (H2)**: sequential vs joint certified clearance (`coupling_gain`), both certified in
  the true current.
* **Asymmetry (H3)**: down- minus upbound certified lower bounds.
* **Statistics**: paired seeds across methods, paired bootstrap of clearance differences, Wilson
  and exact Clopper-Pearson bounds for contact probabilities. With n_mc_rh = 10, a zero-contact
  result only bounds the contact probability by 26 % (95 %); RH contact rates are therefore
  indicative, and the paired clearance differences and nominal outcomes carry the evidence.

### 3.4 Benchmark realism
* Real case: St. Louis (IENC geometry, USGS ADCP currents, 4 bridges). For the 105 m GMS the spans
  (158-286 m) are wide; the case tests realism and robustness rather than discrimination. The
  current-scale sweep (0.5-1.5 x measured) is the stress dimension (high water); the outer bound
  and certificates report what is provable there. Vicksburg is kept as a later extension.
* Synthetic grid: realistic opening widths (4 B and 6 B, i.e. 38-57 m for the GMS, typical of
  Class Va bridges), spacings 1.5-6 L, offsets 0-1 L, 0-2 m/s currents. It contains easy, hard and
  undetermined cases; nothing is tuned towards a method.
* Not included: sampling-based kinodynamic planners (RRT*, hybrid A*). They provide neither
  certificates nor infeasibility proofs, and with lower hull/dynamics fidelity would be weaker
  baselines; adding one is possible future work.

### Plan-to-replay consistency on the real reach (open-loop diagnostic)
Synthetic cases: the replayed trajectory stays within millimetres of the plan. St. Louis (3.4 km):
~11 m with the previous finite-difference current Jacobian of the projected field, ~5 m with the
analytic Jacobian (now used; identical to the planner's formula). Still water on the same reach:
4 mm; uniform 1.5 m/s current: 6 cm. The remaining drift grows exponentially (heading error doubling
every ~350 m): in the measured shear flow the open-loop dynamics amplify ~1e-6 discretisation
differences; upbound in the 2020 field the replay diverges completely (see section 2). This is why
the certificate uses the plan with its feedback controller. A planner step of 10 m instead of 15 m
did not reduce the drift (tested with the earlier finite-difference Jacobian).

---------------------------------------------------------------------------------------------------
## 4. Remaining limitations to state in the paper
1. Certificates are nominal (exact model, nominal current); robustness is empirical (Monte Carlo).
2. Assumption A is validated by simulation, not proven; checked on every trajectory.
3. The outer bound ignores yaw inertia; undetermined bands can be wide for short spacings.
4. NLP solutions are local; the bracket [m_lo, m_hi] quantifies the possible sub-optimality.
5. Bank/pier hydrodynamic interaction, squat and wind are not modelled; GMS speed is fixed near U0.
