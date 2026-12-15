# Literature B — training-free planning/control in confined waters (compiled 2026-12-15)

Source: literature sub-survey (42 DOIs resolved in OpenAlex). Key items and limitations.

## Exact hull footprint (calm water)
- Martinsen, Lekkas, Gros (2019) IFAC doi:10.1016/j.ifacol.2019.12.290 — docking OCP, hull in convex set.
- Bitar, Martinsen, Lekkas, Breivik (2020) IFAC doi:10.1016/j.ifacol.2020.12.1451; IEEE Access
  doi:10.1109/ACCESS.2020.3035256 — hybrid A* with optimal primitives + OCP in a convex corridor;
  constraints only at sample points; current assumed zero.
- Martinsen et al. (2020) IEEE Access doi:10.1109/ACCESS.2020.3037171; (2022) IEEE TCST
  doi:10.1109/TCST.2021.3094617 (Delaunay + best-first + collocation, point vehicle).
- Bergman, Ljungqvist, Linder, Axehill (2020) CDC doi:10.1109/CDC42340.2020.9303746 — lattice +
  receding-horizon NLP, supply vessel, no disturbances.
- Zhang, Liniger, Borrelli (2021) IEEE TCST doi:10.1109/TCST.2019.2949540 — OBCA (dual exact SD).
- Helling & Meurer (2021 ACC doi:10.23919/ACC50511.2021.9482890; 2023 TCST
  doi:10.1109/TCST.2023.3259822) — dual collision constraints in path-following MPC.
- Moser, Huang, Abel (2023) ECC doi:10.23919/ECC57647.2023.10178205 — NMPC, 105 m rudder-steered
  inland ship, Dortmund-Ems canal, dual SDF; simulation only.
- Miyauchi et al. (2022) OE 245:110390 doi:10.1016/j.oceaneng.2021.110390 — MMG berthing, CMA-ES.
- Tsolakis, Negenborn, Reppa, Ferranti (2024) IEEE T-ITS doi:10.1109/TITS.2024.3357284 — MPCC.
- Jin, Zhang, Wang (2026) OE 362:126544 doi:10.1016/j.oceaneng.2026.126544 — Frenet planning, Yangtze.

## Search/sampling
- Huang & Abel (2022) IEEE IV doi:10.1109/IV51971.2022.9827320 — A*-guided sampling, Abkowitz inland ship.
- Enevoldsen, Blanke, Galeazzi (2022) OE 261:112078 doi:10.1016/j.oceaneng.2022.112078.
- He, Mansuy, Verwilligen, Delefortrie, Lataire (2024) OE 312:119172 doi:10.1016/j.oceaneng.2024.119172.
- Zhang, Chen, Chen, Mou (2023) OE 269:113546 (bridge area, anisotropic FM, point vehicle).
- Gan et al. (2025) OE 331:121303 doi:10.1016/j.oceaneng.2025.121303.

## Flow-aware
- Lolla et al. (2014) Ocean Dyn doi:10.1007/s10236-014-0757-y — level-set time-optimal paths (point).
- Doshi et al. (2022) CDC doi:10.1109/CDC51059.2022.9993328 — HJ multi-time reachability.
- Caharija et al. (2016) IEEE TCST doi:10.1109/TCST.2015.2504838 — ILOS (crab compensation).
- Zhang, Dhyani, Ringsberg et al. (2025) OE 334:121592 doi:10.1016/j.oceaneng.2025.121592 — NMPC
  path following with modified MMG (shallow water, bank, current) — tracking only.

## Certificates
- HJ/viability: Mitchell, Bayen, Tomlin (2005) doi:10.1109/TAC.2005.851439; Weekly et al. (2014)
  IEEE T-RO doi:10.1109/TRO.2014.2327288 (river, point model); Panagou et al. (2009).
- CBF: Basso et al. (2020) CCTA doi:10.1109/CCTA41146.2020.9206276; Lee & Kim (2026) OCEANS;
  González-García et al. (2025) IROS (deadlocks in narrow passages).
- Wabersich & Zeilinger (2021) Automatica doi:10.1016/j.automatica.2021.109597 (safety filter).
- Ahmadi et al. (2025) IFAC doi:10.1016/j.ifacol.2025.10.113 — robust MPC + CBF, point footprint,
  heuristic min-max, no recursive feasibility proof.
- de Vries et al. (2022) ICRA doi:10.1109/ICRA46639.2022.9811608 — Amsterdam canals, discs.
- Lutz & Lachmeyer (2023) LNCE doi:10.1007/978-981-19-6138-0_85 — automatic lock entry.

## Benchmarks
- CommonOcean (Krasowski & Althoff 2022, ITSC doi:10.1109/ITSC55140.2022.9921925) — open water.
- Pohang canal dataset (IJRR 2023 doi:10.1177/02783649231191145) — perception.
- No public benchmark of narrow openings with current fields and elongated hulls.

## Limitations synthesis (for misaligned openings under current)
1. Required width depends on drift: L|sin th| + B|cos th|, sin th ~ v_c/U. Point/disc/ellipse
   methods cannot represent it; exact-polygon methods assume no current. Speed-drift trade-off
   (slower -> more crab, less rudder authority) not modelled by any planner.
2. Constraints at discrete samples only (inter-sample clipping); no continuous swept-hull constraint.
3. Homotopy/opening choice: local NLPs inherit front-end homotopy.
4. Flow fidelity worst at openings (pier cross-flow, bank effects) — planners assume calm/uniform.
5. No formalised point of no return / commitment before an opening.
6. Guarantees partial (CBF myopic/deadlock; robust MPC without recursive feasibility; HJ low-dim).
7. Evidence base thin; no common benchmark.

## Candidate baselines
- Search + OCP with exact hull polygon (Bitar 2020; Bergman 2020) — reimplement with current.
- Receding-horizon NMPC with dual SDF (OBCA; Helling & Meurer) — short-horizon myopia test.
- Channel-frame MPCC/Frenet NMPC.
- Current-aware point planner (anisotropic FM) + tracker (ILOS / NMPC).
- CBF safety filter (deadlock/myopia).
- HJ reachability oracle on reduced model (hj_reachability) for scoring.
