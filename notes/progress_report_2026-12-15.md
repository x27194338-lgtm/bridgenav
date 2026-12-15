# Progress report — 2026-12-15

> **Update (session 2, same day): independent review of the certificate and the baselines.**
> Full write-up: `notes/certificate_and_baselines_review.md`. Summary of what changed:
> - The former "verified margin" was a geometric re-check of the optimiser's own states. It is
>   replaced by a real certificate (`certify.py`): the planned rudder schedule is replayed in the
>   exact model (DOP853, 1e-9), exact signed distances to every obstacle and to land, a rigorous
>   continuous-time bound between samples, rudder/rate limits and an integration-error estimate.
>   The hull footprint is now the circumscribing L x B rectangle.
> - New outer bound (`bounds.py`): conservative dynamic programming over a kinematic relaxation
>   (envelope of speed, drift and rate of turn of a point near the pivot point, measured from
>   extreme manoeuvres in still water and in the scenario's current) gives m_hi >= m*. Every case
>   is now CERTIFIED (m_lo > 0), PROVEN_INFEASIBLE (m_hi < 0) or undetermined (NO_CERTIFICATE /
>   SOLVER_FAILURE); undetermined cases are never reported as infeasible.
> - Baselines: the horizon study now compares RH-2L/4L/8L with OURS-RH (identical machinery, full
>   look-ahead), removing the confound between look-ahead and replanning; BLIND-RH tests whether
>   feedback compensates for ignoring the current. Contact probabilities use exact Clopper-Pearson
>   bounds (the "scenario-approach" label was incorrect).
> - Smoke case (spacing 3L): bracket 15.57 m <= m* <= 19.37 m; nominal closed-loop clearance OURS
>   15.2, OURS-RH 15.1, RH-8L 15.1, RH-4L 14.8, RH-2L 10.1, BLIND-RH 7.4, BLIND 2.0 m, CL-ILOS contact.
> - Server package: 900 + 288 + 96 cases, ~110-150 CPU-h in total (README section 3).
> Sections 3-6 below describe the state before this review and are kept for the record.

## 1. Research question (selected after the literature and standards surveys)
How should an autonomous ship plan its passage through **consecutive, misaligned bridge openings
in a non-uniform river current**, and how can it know — before committing — whether a safe passage
exists and with what clearance?

Why this problem:
- **Importance.** Bridge allisions are frequent on inland rivers (USCG: 2,692 barge-tow allisions at
  559 US bridges in 1992–2001) and catastrophic in rare cases (Key Bridge 2024, Lixinsha 2024).
  Recent NTSB investigations at the paired Vicksburg bridges (2019, 2025) cite high water and
  current. Misaligned consecutive spans are a documented bottleneck (Seine in Paris, Wuhan,
  St. Louis, Columbia River I-5/BNSF "S-curve").
- **Novelty.** No study poses consecutive/misaligned openings as a planning problem; exact-hull
  planners assume calm water and current-aware planners treat the ship as a point; nobody models the
  speed–crab trade-off, certified clearance or the commitment point at openings; no public benchmark
  combines real bridge geometry, measured currents and validated hulls. Design codes (GB 50139,
  PIANC, USCG, Dutch RVW) do not relate offset, spacing, current and manoeuvrability (they prescribe
  "aligned and adjacent" or "far apart", otherwise simulation).
- **Solidness.** All ingredients are public and verified: USACE Inland ENC geometry, USGS multibeam +
  ADCP current surveys at the St. Louis Poplar Street/MacArthur pair (2020, 2024), validated hull
  models (KVLCC2 MMG; inland motor vessel, Yang & el Moctar 2024).

## 2. Insight and hypotheses
Clearance through consecutive misaligned openings is limited less by *where* the ship goes than by
*how its hull is oriented when it gets there*: current-induced crab and manoeuvre-induced yaw set the
swept width, and the current also stretches every manoeuvre along the river. The openings must
therefore be negotiated jointly, with the hull geometry, the ship's own dynamics and the actual
current field — something decoupled path-then-track, current-blind or short-horizon planners
cannot do.
- H1: path-then-track and current-blind planners lose most margin (or fail) under strong oblique
  current, downbound transit and misaligned openings; the joint kinodynamic planner keeps margin.
- H2: optimal passages show inter-opening coupling (pre-positioning at the first opening).
- H3: strong up/downbound asymmetry; computable navigability limits per vessel and site.
- H4: short-horizon receding-horizon control runs into dead ends; required look-ahead scales with
  lateral agility and current advection.

## 3. Method (implemented, `src/bridgenav/planner.py`)
Spatial-domain (arc-length) direct multiple shooting of the full manoeuvring model in the current
field; **max–min clearance** objective (stage 1 = certified navigability margin), then minimum-effort
smoothing with the margin held (stage 2); **swept separation** — one separating line per pier and
shooting interval shared by both interval ends — so the clearance holds between nodes (the
inter-sample gap noted in the literature); rudder reserve (plan ≤ 20°, RVW criterion); robust
solving by multi-start, track-then-optimise initialisation and homotopy-preserving separator bounds;
independent polygon verification of every plan; TV-LQR tracking in closed loop.

## 4. Verification status (local)
- MMG KVLCC2 reproduces the published simulations (turning indices within ~4%, overshoots within
  0.6°/1.9°); inland model matches the reference implementation to machine precision.
- Planner model vs time-domain simulator: max 6 cm / 2 cm position error over 450–770 s in a
  non-uniform oblique current.
- Measured current representation: RMS vector error 0.156 m/s against the 1,639 ADCP samples
  (leave-one-transect-out 0.12–0.19 m/s).
- 6 automated tests pass; all runners and the aggregator pass smoke tests.

## 5. Preliminary evidence (single small cases — indicative only)
Synthetic misaligned pair (inland vessel; spacing 3L; offset 0.5L; openings 5B; 1.5 m/s downbound,
15° oblique flow): nominal closed-loop clearance — ours 15.3 m; receding horizon 4L 14.8 m;
receding horizon 2L 9.5 m; current-blind plan 1.7 m (planned 17.4 m); tuned conventional track pilot:
contact. The current-aware plan exploits the oblique current to make the lateral shift (little rudder).
St. Louis (measured current, four bridges): certified margin 74.3 m (down) / 74.0 m (up), limited by
the 158 m Eads span; tuned sailing-line pilot also safe (62.5 m) but needs more rudder under
perturbations.

## 6. Server experiments (see README_EXPERIMENTS.md)
1. Navigability-margin sweep (900 cases): maps of certified margin over spacing × offset for two
   hulls, two opening widths, currents 0/1/2 m/s, up/downbound, 0°/15° oblique; joint vs sequential
   margins (H2), up/down asymmetry (H3); overlay of GB 50139 / RVW spacing rules.
2. Closed-loop Monte Carlo (192 cases, 50 MC; paired seeds): conventional, current-blind, ours,
   tracker ablation, receding horizon 2L/4L (H1, H4); contact rates with Wilson intervals,
   clearance percentiles, scenario-approach certificate.
3. St. Louis real case (64 cases): two surveys, four current scales, both directions.

## 7. Open items
- Verify the inland model's coefficient tables against the original paper (publisher page shows a
  CAPTCHA to automated access; the user can download the open-access PDF manually).
- Optional second real site (Vicksburg; IENC geometry ready, current to be derived from USGS gauge
  + raw ADCP).
- Limitations to state: no bank/pier hydrodynamic interaction forces; depth-averaged currents;
  GMS speed fixed near its reference speed (KVLCC2 has explicit propulsion).
