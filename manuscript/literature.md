# Literature map

How the paper positions itself, by theme. **In bib** = already in `paper/refs.bib`. **New** = verified this
phase (OpenAlex/Crossref/publisher record; ✓ = abstract also checked by me), not yet in the bib.
Verification rule: title, authors, venue and DOI from a retrieved record; numbers only from text we read.

---

## 1. Bridge passage safety and its regulation (significance)
- AASHTO (2009); Larsen (1993); Frandsen (1991): allision design models; the ship's control does not enter. **In bib.**
- Zuo et al. (2026), Ocean Eng. 352, 124509: AIS behaviour at the Nanjing bridge. The 95 % lane narrows from
  about 240 m to 80–90 m at the span, starting about 2.5 km upstream; downbound ships prepare earlier.
  **In bib** (`zuo2026influence`).
- Mansuy, Candries, Eloot, Page (2023), PIANC Smart Rivers 2022, LNCE 264, 186–200, doi:10.1007/978-981-19-6138-0_17:
  full-mission simulation of the Seine in Paris. The binding bottleneck is the succession of narrow
  non-aligned openings, and limits are set as maximum water levels per ship type. **In bib** (`mansuy2023seine`).
  Companion: Mansuy et al. (2023), TransNav 17(1), 25–31, doi:10.12716/1001.17.01.01: the safe water
  level depends on beam. **New.**
- USCG (2019) high-water safety zone at St. Louis. **In bib.**
- Luo, Guedes Soares, Zou (2014), Int. J. Maritime Eng. 156(A1), doi:10.5750/ijme.v156iA1.918: tank tests;
  the safe pier distance grows with current speed. **New.**
- Guo, Qiu, Wu, Wang (2022), J. Bridge Eng. 27(11), 04022108, doi:10.1061/(ASCE)BE.1943-5592.0001958:
  aberrant-collision probability with wind and current drift. **New.**
- Wang et al. (2026), Sci. Rep. 16, 11707: cross-flow limits of 0.35–0.60 m/s and acceptable cross-flow
  lengths. **In bib** (`wang2026crossflow`).
- Chen, Huang, He, Hao (2026), Appl. Sci. 16(9), 4477, doi:10.3390/app16094477: adaptive MPC in
  bridge-restricted waterways, with maximum route deviation under 53 m. This shows how far current practice is
  from pier-clearance precision. **New.**
- Geng et al. (2023); Miao et al. (2025); Nakamura et al. (2026); Hörteborn & Ringsberg (2021, 2025); Li et al.
  (2026) on unsafe passages and alignment lead time; Son et al. (2020); Lei et al. (2021). **In bib.**

**Position:** the field describes risk (AIS), sizes spans (codes, CFD) or simulates passages (full mission).
No work plans or controls a ship through consecutive openings under current uncertainty with a quantified
clearance risk. The search for 2018–2026 work found none.

## 2. Control of ships in currents (competitor classes)
- Guidance with current compensation: ILOS/ALOS (Fossen, Lekkas, Caharija); current observers (Belleter 2019;
  Fossen 1999); offset-free MPC (Pannocchia 2003); in-situ currents in MPC (Medagoda 2012); GP current fields
  (Lee 2019, To 2021). **In bib.**
- **Observer + nonlinear MPC (certainty equivalence), the dominant practical class:**
  - Abdelaal, Fränzle, Hahn (2018), Ocean Eng. 160, 168–180, doi:10.1016/j.oceaneng.2018.04.026. The
    most-cited NMPC with a disturbance observer for vessels. **New.**
  - Kosch et al. (2021), ECC, 2251–2256, doi:10.23919/ECC54610.2021.9655183: river ferry, HIL, tracking error
    below 5 m. **New.**
  - Wang, Zhu, Wen, Tian (2025), Ocean Eng. 328, 121074: EKF + fixed-time observer + NMPC, IAE/ITAE. **New**
    (read in full).
  - Zhang et al. (2025) NMPC for inland vessels. **In bib.**
  - Yao et al. (2026), Ocean Eng. 377, 129924, doi:10.1016/j.oceaneng.2026.129924: MPC path following
    against current gradients, Yangtze (keywords only; **must be read** before finalising novelty claims).
    **New ✓.**
- **Stochastic MPC with a fixed pre-stabilising feedback (constraint tightening):**
  - Hewing & Zeilinger (2018), IEEE CDC, 5182–5188, doi:10.1109/CDC.2018.8619554: the canonical recipe based on
    probabilistic reachable sets. **New.**
  - Park, Lee, Kim (2023), UR, doi:10.1109/UR57808.2023.10202550: SMPC for a ship with an auxiliary feedback.
    **New.**
  - Tan et al. (2020), IEEE Access 8, 579–588, doi:10.1109/ACCESS.2019.2962061: USV SMPC, CVaR → SOC. **New.**
  - Çerçi & Yalçın (2026), Automation 7(1), 10: observer + probabilistic constraints. **New.**
  - Mesbah (2016); Hewing (2020) cautious MPC. **In bib.**
- **Tube / robust MPC:**
  - Zhang, Sun, Liu (2017), Ocean Eng. 143, 125–132, doi:10.1016/j.oceaneng.2017.07.057. **New.**
  - Lee, Tran, Kim (2022), IFAC-PapersOnLine 55(31), 301–306, doi:10.1016/j.ifacol.2022.10.446. **New.**
  - Tang et al. (2024), IEEE Trans. Transp. Electrif. 10(4), 10374–10387, doi:10.1109/TTE.2024.3382032.
    **New.**
  - Wang et al. (2024), ICRA, 6089–6095, doi:10.1109/ICRA57147.2024.10610620. **New.**
  - Mayne (2005). **In bib.**

**Position:** our competitors cover the three information patterns and two objectives. Two classes are
covered only partly:
- *SMPC with a fixed current-feedback gain*: our CCP tightens for the tracker alone. Its natural
  current-feedback version, a plan tightened for the closed loop of the fixed H2 (LQG) gain, is the
  cleanest test of whether co-designing the feedback matters. Planned (`experiments.md`).
- *Observer + NMPC*: RH-CE re-plans with an on-board current estimate (certainty equivalence) but takes the
  estimate from the log; a motion-observer variant would complete the class.

Tube MPC is worst-case and would be very conservative against a Gaussian error field. Argue it and do not
implement it.

## 3. Planning under uncertainty and covariance steering (method lineage)
- Ridderhof & Tsiotras (2022) JGCD (closest); Ridderhof et al. (2019, 2020); Okamoto & Tsiotras (2018, 2019);
  Pilipovsky & Tsiotras (2024); Rose et al. (2025) REVISE (read in full: state-history feedback, frozen field,
  sigma points; toy dynamics). **In bib.**
- Affine disturbance feedback / purified outputs: Ben-Tal (2004, 2006), Löfberg (2003), Goulart (2006), Skaf &
  Boyd (2010), Kotsalis (2021); preview control: Tomizuka (1975). **In bib.**
- SCP: Mao (2016), Malyuta (2022). **In bib.** Lew, Bonalli, Pavone (2020), ECC, 1871–1878,
  doi:10.23919/ECC51009.2020.9143595: chance-constrained SCP with signed-distance obstacles, the closest
  solver-level analogue. **New ✓.** Say what we add: feedback co-design on a measured disturbance, a hull
  clearance at many items, and calibrated errors.
- Risk-aware planning in uncertain flows:
  - Subramani & Lermusiaux (2019), CMAME 353, 391–415, doi:10.1016/j.cma.2019.04.033 (travel-time risk,
    open-loop). **New.**
  - Pereira et al. (2013), J. Field Robot. 30(5), 741–762, doi:10.1002/rob.21472. **New.**
  - Albarakati et al. (2021), IEEE JOE 46(4), 1082–1098, doi:10.1109/JOE.2021.3063196. **New.**
  - Doering et al. (2023), IEEE CDC, 7055–7060, doi:10.1109/CDC49753.2023.10383383 (HJ reachability,
    stranding). **New.**
  - Nuñez et al. (2023), IROS, 10543–10550, doi:10.1109/IROS55552.2023.10341431 (CVaR ship routing).
    **New.**
  - Subramani et al. (2018) and Lolla (2014). **In bib.**

**Position:** these planners optimise time, energy or stranding at ocean scale, open-loop or with worst-case
reachability. None plans at the scale of structures for a clearance quantile with feedback on a measured
current.

## 4. Sensors: what "measuring the current" really means (formulation)
- IMO Res. MSC.96(72) (2000): the speed log must be accurate to within 2 % of speed or 0.2 kn, whichever is
  greater. This holds only free of shallow water, current and tide effects; athwartship through-water speed is
  optional. IMO MSC.334(90) (2012): carriage. **New** (read from the official PDFs by the literature agent).
- Joyce (1989), J. Atmos. Oceanic Technol. 6(1), 169–172: scale and alignment are the two calibration
  parameters. **New.**
- Pollard & Read (1989), J. Atmos. Oceanic Technol. 6(6), 859–865,
  doi:10.1175/1520-0426(1989)006<0859:AMFCSA>2.0.CO;2. **New ✓.**
  - After calibration: misalignment σ < 0.2°, scale σ < 0.3 %.
  - Day-to-day: up to 1° and 2 %, from gyro wander and Doppler spectra.
  - Gyro bias of 2° after a 90° turn, with 0.5° persisting for over 20 min.
  - Current accuracy limit about 0.05 m/s at a ship speed of 5 m/s.
- Trump & Marmorino (1997): misalignment varies with heading (σ 2.4°). Griffiths (1994): gyro 2–3° against
  0.05° with GNSS heading. Kinsey & Whitcomb (2007), IEEE JOE: in-situ Doppler alignment. Dalheim & Steen
  (2021), Ocean Eng. 235, 109423: Doppler speed-log precision is questionable. **New.**
- Inazu & Shimada (2026), Mar. Geod. 49(6): the lever arm between GNSS antenna and rotation centre
  contaminates current estimates during turns. **New.**

**Consequence for the formulation:** our robustness truth (log scale +2 %, misalignment +1°) is the documented
day-to-day error of a shipboard Doppler system, not an extreme case. The measured current must be modelled
with a constant scale and misalignment (plus heading bias), whose size depends on the calibration tier
(calibrated with GNSS heading: about 0.3 % / 0.2°; uncalibrated or gyro only: about 2 % / 1–3°). A
misalignment produces a current error of about U·ε across the ship, nearly indistinguishable in the measured
current from a coherent rotation of the flow.

## 5. Current-prediction error (error model)
- Szupiany et al. (2007), J. Hydraul. Eng. 133(12), 1299–1309: single moving-boat transects differ from
  10-min means; at least five transects are needed. **New.**
- Muste et al. (2004), Flow Meas. Instrum. 15(1); Tarrab et al. (2012), WRR 48(6): turbulence errors.
  Despax et al. (2023), WRR 59(1): ADCP uncertainty propagation. **New.**
- Di Baldassarre & Montanari (2009), HESS 13(6), 913–921, doi:10.5194/hess-13-913-2009: rating-curve
  discharge uncertainty of 6.2–42.8 % at 95 % (mean 25.6 %, Po). McMillan et al. (2012), Hydrol. Process. 26:
  often above 40 %. **New.**
- Flora & Khosronejad (2022), Environ. Fluid Mech. 22(5): discharge error acts everywhere, roughness error
  near banks. **New.**

**Consequence:** our 10 % discharge error is a 1σ value (about ±20 % at 95 %), inside the published range and
modest. A sweep from 5 to 25 % belongs in the robustness study. The global-plus-local structure of our error
model (scale and direction plus a short-range field) matches the hydrodynamic literature.

---

## Unverified (do not cite yet)
- The bridge-area cross-flow limit in GB 50139 (about 0.3 m/s?): we cite the code but have not extracted the
  number.
- The VNF Seine water-level thresholds.
- The content of Yao et al. (2026) beyond keywords.
- Residual misalignment after the Kinsey–Whitcomb / Troni–Whitcomb calibration.
- Speed-log carriage on non-SOLAS inland vessels (ES-TRIN).
