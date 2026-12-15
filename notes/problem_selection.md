# Problem selection — DECISION (2026-12-15)

## Selected problem
**Kinodynamic passage planning with a feasibility certificate for ships transiting consecutive,
misaligned (and skewed) bridge openings in non-uniform river currents.**

Given a bridge group (pier polygons, designated navigation spans, banks), a vessel with a validated
manoeuvring model and its exact hull footprint, and a (measured or modelled) depth-averaged current
field with uncertainty: compute a passage that maximises the minimum hull clearance to piers and
banks, and certify — before the vessel commits — whether a safe passage exists and with what margin.

## Why (importance / novelty / solidness)
- Importance: bridge allisions are frequent on inland rivers (USCG: 2,692 barge-tow allisions at
  559 US bridges in 1992-2001) and catastrophic in rare cases (Key Bridge 2024, Lixinsha 2024).
  NTSB attributes recent Vicksburg allisions (2019, 2025) to high water/current at a paired,
  skewed bridge below a bend. Misaligned consecutive spans are a recognised bottleneck (Seine in
  Paris; Wuhan; St. Louis harbour; Columbia River I-5/BNSF "S-curve"). Autonomous inland vessels
  need this capability, and design standards (GB 50139, PIANC) rely on empirical rules.
- Novelty (Lit A, Lit B): no work poses consecutive/misaligned openings as a planning problem;
  exact-footprint planners assume calm water; current-aware planners are point-mass; no planner
  models the speed-crab trade-off; no certified clearance or commitment analysis for openings;
  no public benchmark combining real bridge geometry, measured currents and validated hulls.
- Solidness: all ingredients are public and verifiable: USACE IENC geometry (piers, spans,
  sailing line; verified for Vicksburg and St. Louis), USGS multibeam + ADCP currents at the
  St. Louis Poplar Street/MacArthur pair (2016, 2020, 2024 surveys), USGS gauges, NTSB reports,
  validated hulls (KVLCC2 MMG verified in E00; GMS inland Abkowitz model, Yang & el Moctar 2024).

## Real sites (from IENC, verified)
- St. Louis harbour (Upper Mississippi, cell U37UM155): MLK (primary span 286 m), Eads (158 m),
  Poplar Street (177 m), MacArthur (197 m) within ~1.9 km; sailing line shifts ~90 m west between
  Poplar Street and MacArthur (~350 m apart) -> misaligned consecutive pair; USGS ADCP at this pair.
- Vicksburg (Lower Mississippi, cell U37LM425): two parallel bridges ~100 m apart, primary spans
  257 m and 244 m, skewed to the sailing line, just below a bend; NTSB MAB-20/09, MIR-26-17, MIR-26-20.

## Hypotheses to test
- H1: path-then-track and current-blind planners lose most margin (or fail) under strong oblique
  current, downbound transit and misaligned openings; a joint kinodynamic planner keeps margin.
- H2: optimal passages show inter-opening coupling (pre-positioning at the first opening) and an
  equal-margin (max-min) structure; planning openings independently misses it.
- H3: current advection (~(1 + V_c/U) stretching of manoeuvres) and crab angle give a strong
  up/downbound asymmetry; per-vessel navigability limits can be computed and compared with
  operational rules (St. Louis high-water RNA; NTSB conditions at Vicksburg).
- H4: short-horizon receding-horizon control runs into dead ends at consecutive openings; the
  required look-ahead scales with lateral agility and current advection.

## Rejected / deferred
- B (fail-safe drift planning): valuable follow-up; failure-mode assumptions harder to validate.
- C (multi-vessel coordination): scheduling literature exists; weak validation data.
