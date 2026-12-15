# Literature A — ship navigation through bridge waterways (compiled 2026-12-15)

Source: literature sub-survey (OpenAlex/SciSpace/web; DOIs checked against OpenAlex unless
marked). Key items only; see the full list in the session transcript.

## Allision risk (mature, assessment-only)
- Larsen (1993) IABSE SED-4 -> AASHTO Method II (AF = N PA PG PC PF), EN 1991-1-7 Annex B.
  Constant aberrancy, Gaussian lateral distribution (sigma = LOA), no dynamics/current.
- Hörteborn & Ringsberg (2021) OE 235:109396 doi:10.1016/j.oceaneng.2021.109396 — AIS failure
  events replayed in a manoeuvring simulator (Monte Carlo); Great Belt dominated by drifting ships.
- Hörteborn et al. (2025) RESS 260:111026 doi:10.1016/j.ress.2025.111026 — STAPS vs IWRAP.
- Hörteborn & Eidem (2025) J Nav doi:10.1017/s0373463325101100 — wrong-course errors cluster in a
  cone from the last turning point (route geometry matters).
- Nakamura, Dietrich et al. (2026) OE 351:124459 doi:10.1016/j.oceaneng.2026.124459 — Dali drift
  hindcast with local hydrodynamics; weak cross-channel gradient drove the turn.
- NTSB Key Bridge: interim report 2025-03-20 (68 bridges asked for Method II assessments); final
  finding 2025-11-18 (blackout from a loose signal-wire connection).
- Iwai & Shoji (1986): allision risk rises when the straight approach is < 8 L or main span < 2-3 L.

## Consecutive / misaligned openings (the gap)
- Mansuy, Candries et al. (2023) LNCE 264:186-200 doi:10.1007/978-981-19-6138-0_17 — Seine in
  Paris: succession of narrow bridges with NON-ALIGNED openings is the bottleneck; fast-time track
  controller + full-mission simulator; admissible water levels per ship type. Closest analogue.
- Eloot & Mansuy (2024) J Phys Conf Ser 2867:012021 doi:10.1088/1742-6596/2867/1/012021 — MPC
  track controllers in shallow/confined water (Paris); sensitivity to wind/bank model mismatch.
- Sang, Tong et al. (2017) Proc IMechE M 231:200 doi:10.1177/1475090216635681 — Wuhan multi-bridge
  capacity (agent-based); Wuhan reach has small spacing, staggered openings, differing axes.
- Liu, Wang et al. (2019) E3S 136:04065 doi:10.1051/e3sconf/201913604065 — effective width of two
  adjacent bridges skewed > 5 deg (static geometry).
- Geng et al. (2023) OE 281:114649 doi:10.1016/j.oceaneng.2023.114649 — pier cross-flow safety range.
- Li, Zhang et al. (2022) Water 14:904 doi:10.3390/w14060904 — GB 50139-2014 limits flow/bridge-
  normal angle to 5 deg, no guidance above it.
- Miao et al. (2025) OE 323:120591 doi:10.1016/j.oceaneng.2025.120591 — CFD self-propelled bridge
  passage (too costly for planning).
- Wang, Tong et al. (2026) Sci Rep doi:10.1038/s41598-026-46860-9 — 2-D flow + 3-DOF MMG, channel
  width thresholds under cross-flow for Chinese inland ship classes (no bridges).

## AIS behaviour
- Lei, Liu et al. (2021) J Nav doi:10.1017/s0373463321000461 — ship domain near bridges.
- Zuo, Liu et al. (2026) OE 352:124509 doi:10.1016/j.oceaneng.2026.124509 — bridge influence area
  (Nanjing Yangtze River Bridge).
- Li, Zhou et al. (2026) JMSE 14:944 doi:10.3390/jmse14100944 — lateral-clearance margin and
  "readiness lead time" (alignment before the opening) as safety measures (bivariate EVT).
- Zhang, Chen et al. (2022) OE 266:113137 doi:10.1016/j.oceaneng.2022.113137 — collision candidates.

## Planning/control in bridge areas (few, single-bridge, no guarantees)
- Zhang, Chen, Chen, Mou (2023) OE 269:113546 doi:10.1016/j.oceaneng.2022.113546 — anisotropic
  fast marching, pier risk + wind/current; geometric path only.
- Chen, Huang et al. (2026) Appl Sci 16:4477 doi:10.3390/app16094477 — VO + adaptive MPC; tracking
  error up to 53 m.
- Liu, Mao et al. (2019) Appl Sci 9:1057 doi:10.3390/app9061057 — improved A* with current.
- Cheng, Zhou et al. (2019) ICTIS doi:10.1109/ictis.2019.8883781 — PID tuned by DE on AIS belts.
- Yuan & Gao (2022) MPE doi:10.1155/2022/7584489 — NMPC, kinematic model, uniform current.
- Xu (2015), Gao et al. (2016) — PSO route planning in Wuhan multi-bridge water (point mass).
- Segovia, Negenborn, Reppa (2022 IFAC; 2025 IEEE T-ITS doi:10.1109/tits.2025.3528184) — passage
  scheduling through cascaded (movable) bridges by MIP; no trajectories.
- Shu et al. (2024) OCM 253:107168 doi:10.1016/j.ocecoaman.2024.107168 — reference path by optimal
  control in ports and waterways.

## Gaps (synthesis)
1. Consecutive/misaligned openings never posed as a planning problem with swept path + dynamics.
2. Planners use no/uniform current; real bridge flow is non-uniform and water-level dependent.
3. No certified pier clearance under disturbance/model error.
4. Risk models and planners are disconnected.
5. No fail-safe (post-failure drift) planning.
6. Traffic rules (designated spans, one-way control) not encoded.
7. Barge tows / pushed convoys rarely modelled; AIS crab angle unused.
8. No open benchmark combining bridge geometry, flow field and AIS ground truth.

## Public data leads
- USGS St. Louis bridges bathymetry + ADCP current surveys (May 2024) doi:10.5066/p14qyf7k.
- ERDC 2-D hydraulic model Vicksburg I-20/Old Hwy 80 (Jones et al. 2020, DTIC AD1102470).
- USCG allision data; NTSB 68-bridge list; JHU bridge-risk ranking.
- Danish Maritime Authority AIS (Great Belt, Little Belt); MarineCadastre AIS (to verify inland).
