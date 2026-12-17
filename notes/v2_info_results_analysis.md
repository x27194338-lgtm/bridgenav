# V2 additions: analysis of the server results (56f8fcc)

Date: 2026-12-17. Results: `results/v2/info_summary/info_report.md` (server), raw runs in `results/v2/rcp_*`.
Analysis plan fixed before the run: `manuscript/experiments.md`, section D. The extra tables beyond the
aggregator come from `python experiments/v2/analyse_info_results.py`, which only reads the results and
takes about a minute.

## 1. Integrity
- 2,354 / 2,354 cases complete in all eight experiment groups, 34 analytic scenes, no failed or short cases.
- `aggregate_info.py --check` re-run locally on the pushed raw files reproduces every server table
  byte-for-byte after line-ending normalisation. The only differences are last-digit floating-point noise
  in two Clopper-Pearson bounds (scipy versions).
- The server commit's author identity is the server's (not the repo-local one); nothing else to note.

## 2. Pre-specified comparisons: verdicts

Benchmark, 23 feasible scenes x 100 paired runs (2,300 runs per navigator):

| id | comparison | failures (discordant a:b) | Holm p | 5 % clearance, scenes a higher : lower | verdict (expected) |
|---|---|---|---|---|---|
| B1 | FUS-RCP vs RCP | 5 vs 5 (1:1) | 1.0 | 17 : 5 | **as expected** (no cost; slight tail gain) |
| B2 | FUS-RCP vs LQG | 5 vs 27 (5:27) | <0.001 | 20 : 2 | **as expected** |
| B3 | CC-LQG vs LQG | 18 vs 27 (12:21) | 0.33 | 17 : 3 | **as expected** (small gain, failures n.s.) |
| B4 | CC-LQG vs RCP | 18 vs 5 (18:5) | 0.032 | 3 : 19 | **as expected** (RCP better) |
| B5 | HIST-RCP vs HFB | 3 vs 37 (2:36) | <0.001 | 19 : 3 | **as expected** (compatibility) |
| B6 | FUS-V1 vs FUS-RCP | 50 vs 5 (50:5) | <0.001 | 5 : 18 | **as expected** (plan matters) |

All six came out as predicted. As in V2, the failure evidence rests on few scenes: 13 of 23 scenes have no
failure for any current-feedback navigator, and only 5 have any failure for RCP, FUS-RCP or HIST-RCP. The
broad evidence is the 5 % clearance: RCP > LQG in 21/23 scenes (median +1.7 m; GMS +2.0 m), RCP > CC-LQG
in 19/23 (+1.1 m), RCP > HFB in 19/23 (+0.6 m).

Information quality, GMS D3, three currents pooled (300 runs per cell):

| truth (log scale / misalignment) | RCP | FUS-RCP | HIST-RCP | LQG | HFB | RH-CE |
|---|---|---|---|---|---|---|
| nominal | 0 | 0 | 1 | 17 | 26 | |
| log_cal (0.3 % / 0.2°) | 1 | 0 | 1 | 16 | 22 | |
| log_imo (3.7 % / 0°) | 1 | 0 | 1 | 26 | 24 | |
| log_day (2 % / 1°) | 65 | 1 | 3 | 70 | 31 | 2 of 75 |
| log_neg (−2 % / −1°) | 10 | 0 | 1 | 70 | 45 | |
| log_gyro (2 % / 3°) | **300** | 5 | 14 | **300** | 96 | |

- I1 (FUS-RCP vs RCP per truth): log_day 0:64, log_gyro 0:295, log_neg 0:10 (all p < 0.002); no
  significant difference for the eleven field and model truths.
- **Misalignment, not scale, is the hazard:** a 3.7 % scale error alone is harmless, while 1° destroys
  measured-current feedback and 3° makes RCP, LQG, POL and CC-LQG fail every run.
- Prior sensitivity (FUS-RCP's assumed log error): a too-tight prior (0.5 % / 0.25°) loses robustness to a 3°
  misalignment (12 vs 5 failures; 5 % clearance 0.3 vs 1.8 m). A wide prior (4 % / 3°) costs about 0.3 m
  of 5 % clearance nominally. The behaviour is graceful, with no cliff.
- RH-CE (certainty-equivalent re-planning) is insensitive to the log error (I3: 1:5, p = 0.22) but is weak
  to begin with (see the envelope).

Envelope, GMS D = 3L, W = 4B (100 runs per point; RH-CE 25):

| navigator | failures at Uc = 0.8 U | strongest current with failures ≤ 1 % | ≤ 5 % |
|---|---|---|---|
| V1 | 48 % | < 0.5 U | < 0.5 U |
| RH-CE | 24 % (6/25) | 0.53 U | 0.71 U |
| LQG | 16 % | 0.53 U | 0.64 U |
| CC-LQG | 15 % | 0.53 U | 0.67 U |
| HFB | 12 % | 0.60 U | 0.71 U |
| HIST-RCP | 1 % | 0.65 U | 0.82 U |
| POL | 4 % | 0.73 U | 0.80 U |
| RCP | 0 % [0, 3.6] | 0.81 U | 0.83 U |
| FUS-RCP | 0 % [0, 3.6] | 0.81 U | 0.84 U |

- The model-predicted envelope (F13) matches the simulation for LQG (0.53 vs 0.53), HFB (0.61 vs 0.60) and
  POL (0.73 vs 0.73). It is conservative for RCP and FUS-RCP (0.75 and 0.77 predicted, 0.81 simulated) and
  optimistic for HIST-RCP (0.69 vs 0.65).
- **Navigable current at 1 % risk: about 1.5 m/s (LQG) → about 2.2 m/s (RCP, FUS-RCP) for this ship,
  +50 %.**
- Width at Uc = 0.8 U: at 3.5 B, FUS-RCP fails 12 %, RCP 19 %, LQG 43 % and V1 71 %. At 3 B everything
  fails (74–99 %, LQG best). The prescient bound is negative there (−0.24 m for the fused information), so no
  linear causal design can keep the 2σ margin. The bound works as a go/no-go test, and risk-optimal designs
  carry no meaning beyond it.

Rudder reserve, tanker downbound (600 runs): with z_d = 4, RCP's failures fall from 5 to 0 and FUS-RCP's
from 4 to 0 (all discordant one way, p = 0.06 / 0.13). The cost is 1.2 m of 5 % clearance (on about 12 m),
and the mean peak rudder drops from 30° to 27°. F10's failure mode is a design parameter, not a flaw.

Prediction under the design model (nominal truth), observed / expected failures: HIST-RCP 0.82, HFB 0.84,
FUS-RCP 0.95, LQG 1.00, V1 1.00, CC-LQG 1.06, POL0 1.11, RCP 1.16, POL 1.28, FUS-V1 1.42.
Design CPU (plan + policy, median): LQG 11 s, CC-LQG 17 s, RCP 50 s, HIST-RCP 92 s, FUS-RCP 102 s (max 830 s).
Online, every affine design is one matrix-vector product per step.

## 3. Real survey-to-survey errors: the one result that went against us

St. Louis ADCP surveys mapped into tight two-bridge geometry: 192 configurations × 10 runs = 1,920 paired
runs per navigator. Failures, and observed / model-expected failures:

| | RCP | POL | FUS-RCP | LQG | HIST-RCP | POL0 | CC-LQG | HFB | V1 |
|---|---|---|---|---|---|---|---|---|---|
| failures | **22** | 31 | 47 | 101 | 100 | 106 | 107 | 116 | 391 |
| obs / expected | 1.8 | 6.5 | **23** | 2.4 | 3.3 | 2.0 | 2.3 | 2.8 | 1.1 |

Configuration-level sign tests are the right unit, because the runs of one configuration share one real
error field:
- RCP beats LQG 17:5 (p = 0.017), HFB 19:3 (p = 0.0009), CC-LQG 16:3 (p = 0.004), HIST-RCP 21:2
  (p = 0.0001) and POL0 17:2 (p = 0.0007). RCP and POL tie (5:6).
- **FUS-RCP is not better than RCP: configurations 5 better, 9 worse (p = 0.42); runs 9:34.**

So the headline claim for RCP transfers to independent, real errors. The information-robust claim for
FUS-RCP does not.

**Mechanism.**
- In the "real" geometry, real-error failures concentrate at the *second* bridge for most designs (CC-LQG
  84 of 105, POL0 85 of 96, V1 151 of 227).
- The history designs fail there exclusively: HIST-RCP 93 of 93, HFB 68 of 70. Direct current feedback
  fails at both: RCP 6 at bridge 1 and 16 at bridge 2, LQG 19 and 32.
- The drift history is model-mediated information. It turns past drift into an estimate of the error at the
  next opening through the error model, whose components are a global scale and rotation plus a field with
  ℓ ≈ 30 m.
- The real residual does not have that structure. After the discharge scale is removed, its along-channel
  correlation is:

  | separation | real surveys | model |
  |---|---|---|
  | 50 m | 0.38–0.59 | 0.29 |
  | 100 m | 0.08–0.21 | 0.007 |
  | 200 m | up to 0.41 (pairs with 2020) | 0 |

- So the real error has structure at the scale of the bridge spacing (100–300 m), which the model has no
  term for. What was learned before bridge 1 is wrong between the bridges.
- *Correction, same day.* The gridded correlations above interpolate between transects 80 m apart, whose
  raw residuals are uncorrelated, so they are weak evidence. The right statistic is the lane-mean
  cross-flow profile. Fitted on non-overlapping lanes and two independent survey pairs at a time
  (`experiments/v2/calib_rotation_scale.py`), it gives:
  - a rotation of 1.6–2.4° varying along the reach (correlation length 150–200 m), with little global part;
  - bootstrap p values of 0.030, 0.045 and 0.17 against one global rotation.

  The conclusion is plausible but only moderately supported by the surveys. The decisive evidence is the
  real-error runs, M1 below. An intermediate version of the fit overstated the evidence (likelihood ratio
  26.7, chi-square p of 2e-6), because of overlapping lanes and a dependent third pair.

  The follow-ups are in the research log and `manuscript/experiments.md`, section E.
- The measured current is local and sees the change when the ship gets there.
- FUS-RCP assumes the log may be biased, so it shifts weight from the measured current to the history, and
  inherits part of the history's fragility. The 23× under-prediction says the design trusts the model's
  link between drift and future error far more than the data justify.
- Ranking by how much a design exploits the error model's structure gives the mis-calibration order:
  - V1, which does not exploit it: 1.1×;
  - direct measurement (RCP 1.8×, LQG 2.4×);
  - history inference (HIST 3.3×, FUS 23×).

**Partial artefact, to keep in mind.**
- The surveys cover 500 m of channel. Outside it the field is held constant, and in the "real" geometry
  the measured section begins only 145 m before bridge 1. This exaggerates the change between approach and
  openings.
- It does not explain the bridge-2 failures, which lie inside the measured section.

**Trade-off revealed:**

| information | robust to log misalignment | robust to non-stationary field error |
|---|---|---|
| measured current | no | yes |
| drift history | yes | no |
| fused, as designed | yes | partly |

A calibrated log (≤ 0.2°) keeps RCP robust in both tests (log_cal 1/300; semireal best of all).

## 4. Is the work "too toy"?

**What is real or validated:**
- hull models: KVLCC2 MMG, GMS;
- sensor errors from IMO and published Doppler-log calibrations;
- error statistics calibrated on three real ADCP surveys;
- real survey-to-survey errors (semireal);
- a real site with real ENC geometry (St. Louis);
- 6,325 cases and 121,190 Monte Carlo runs, paired by seed, with a pre-specified analysis. This is far
  beyond the norm for the field.

The three reference papers: Wang 2025 used synthetic disturbances and 10 repetitions; REVISE used toy
dynamics; Zuo 2026 analysed real data, with no control.

**What is synthetic and will be attacked:**
1. Geometry: a straight channel with two bridges and parametric spacing, width and offset. Real non-aligned
   successions exist (Seine in Paris, Mansuy 2023), but the paper does not yet anchor its parameters to
   them.
2. Flow physics: a uniform mean current plus a Gaussian random error. There is no contraction, cross-flow or
   wake at the piers, although these are the physics of a bridge passage.
3. In the main benchmark the "truth" is drawn from the planner's own error model. Section 3 shows this is
   exactly where the model-based designs look best and where the calibration claim (obs/exp ≈ 1) is
   self-referential.
4. Half of the scenes are non-discriminative, including most tanker scenes, with margins of 5–50 m. The
   real St. Louis site gives no contacts at all.

Verdict: rigorous but stylised. Internal validity is strong; external validity rests on the semireal test
alone, which RCP passes and FUS-RCP fails. A reviewer would accept the comparisons and question the
scenario layer.

## 5. Is the method "SOTA" and is it innovative?

**Performance.** Against one representative of each competitor class, with the same information, plan
library and constraints:
- H2-optimal LQG;
- stochastic MPC with a fixed pre-stabilising feedback (CC-LQG);
- certainty-equivalent re-planning with the optimal GP current estimate (RH-CE, a stronger version of
  observer + NMPC than EF-NMPC);
- REVISE-type state-history covariance steering (HFB);
- ILOS.

RCP raises the navigable current at 1 % risk by 50 % and has 4–5 times fewer failures than every
current-feedback competitor under real errors. On this problem it is the state of the art by a clear
margin.

**Novelty.** The ingredients are established:
- affine or purified-output feedback (Goulart 2006; Skaf & Boyd 2010);
- chance-constrained covariance steering (Okamoto & Tsiotras; 2024–26 work by Tsiotras and Oguri);
- SCP (Lew 2020).

A control reviewer would call RCP an application of chance-constrained covariance steering. What is new:
- the problem class: clearance quantiles at a sequence of openings, under a spatial current-error field
  sampled along the passage, so the disturbance is strongly correlated and measuring it pays;
- the information structure: a measured disturbance with structured sensor bias, drift history, and the
  prescient bound as the value of an information set;
- the findings: coherent error dominates; allocation beats tightening; a 1° log misalignment turns the best
  design into the worst; the operating envelope.

The innovation is in the formulation, the bound and the insight, not in new control theory. That is the
normal profile of a strong Ocean Engineering paper. It must be argued explicitly; it is not yet.

## 6. Recommended next steps (ordered by value per effort)
1. **Error model with a between-bridge scale** (small).
   - Add an along-channel component with ℓ_m ≈ 100–300 m, calibrated on the three surveys' correlation
     functions.
   - Re-design RCP and FUS-RCP with it, then re-run semireal for RCP, FUS-RCP, HIST-RCP and LQG.
   - It addresses the main negative result and the 2–20× under-prediction, and it is a calibration
     improvement rather than a new method.
   - If FUS-RCP then matches RCP on real errors, the information-robust claim stands; if not, the trade-off
     in section 3 becomes a finding.
2. **Physics-based flow at the openings** (medium to large).
   - Run 2D shallow-water solutions (ANUGA, open source) of the two-bridge geometry with real-scale piers at
     several discharges.
   - Truth: the flow at the true discharge and roughness. Prediction: the forecast discharge.
   - This removes "truth drawn from our own model", adds contraction, cross-flow and wakes, and directly
     answers "toy". Anchor the geometry parameters to documented reaches (Seine in Paris, Yangtze).
3. **Reframing** (writing only):
   - position RCP in the covariance-steering lineage;
   - map each competitor to its literature class;
   - lead with design + bound + requirement: what a ship must know (misalignment ≤ about 0.5°, a tolerance
     curve that is cheap to compute), how to use it, and when no design can help (the go/no-go bound).
4. Not recommended: a new method class (RL, DR-MPC, receding-horizon RCP). They add no insight the data ask
   for, and the user prefers training-free methods.

All extra tables in sections 2–4 (sensor tiers by current, semireal by configuration and bridge, residual
correlation, scene discrimination) are printed by `experiments/v2/analyse_info_results.py`.
