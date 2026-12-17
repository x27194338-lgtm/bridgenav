# v2 method: risk-calibrated passage planning (RCP)

Refocus (user, 2026-12-17): V2 must deliver a genuine methodological improvement for autonomous
passage through consecutive bridge openings in river currents. The theory of v2 (Galilean and crab
decomposition, time compression) becomes supporting physical insight.

## 1. Where the current approach and the state of the art fall short (evidence)
- **Nominal plans fail under realistic current error.** v1 plan (max-min clearance, multistart NLP)
  executed by its TV-LQR tracker; GMS, D = 3L, Delta = 0.5L, W = 4B; v1 perturbation model (speed
  scale 10 %, direction 3 deg, correlated field 0.15 m/s): contact in 9/20 (down +0.4), 14/20
  (up -0.3), 10/20 (still) runs (dev_policy_nl, paired seeds). Plans with 10-13 m nominal
  clearance.
- **Mechanism (diag_failures).** Failures are lateral drift built up over the last ~400 m before an
  opening by the unexpected cross-current (dn up to 19 m), not heading errors. The field part of the
  current error dominates (diag_fragility: field alone 2/5/4 of 10, scale or direction alone
  <= 1/10).
- **Feedback re-tuning is not enough.** Integral action (LQI): no gain; naive current observer with
  crab feed-forward: worse downbound (lag vs. field correlation); stiff TV-LQR: partial gain in still
  water/downbound but rudder demand beyond 35 deg (linear model: sd 85 deg) upbound.
- **Uniform safety margins cannot help a max-min plan** (max min (c - m) = max min c - m).
- **The max-min objective is not unique**: away from the binding opening the v1 plan is arbitrary;
  the upbound plan above sails a 350 m loop with +-60 deg heading on the approach (exec stage 2),
  which the tracker cannot follow (4 m clearance lost in the unperturbed run).
- **Real currents**: survey-to-survey residuals at the St. Louis bridges (USGS 2016/2020/2024, after
  scaling to the same mean speed): rms 0.06-0.18 m/s along, 0.05-0.13 m/s across the channel
  (4-10 % of the mean speed), e-folding 60-80 m along and 30-50 m across the channel
  (calib_current_uncertainty.py). The field error is real and rough; the discharge (scale) is an
  additional, global error.

## 2. Key insight
Safety at an opening is decided by the CLOSED-LOOP dispersion of the hull's lateral position
there, which a nominal plan ignores and a tracker tuned for tracking does not minimise. The
dispersion is predictable: along a plan, the deviation dynamics are linear to first order in the
current error, which is a Gaussian random field; the vessel itself measures the current error
(GNSS minus speed log) on its way, and the field is correlated, so a causal feedback on the
measured current can anticipate the drift. Plan and policy must be designed together.

## 3. Method
1. **Closed-loop risk model** (src/bridgenav/stochlin.py). Spatial (arc-length) linearisation of the
   ship model along the plan with the current-velocity error and the encountered-current
   acceleration error as inputs; the error field W along the plan with covariance C (global scale,
   direction, correlated field; data-calibrated or v1 model); TV-LQR feedback; sensor noise. Every
   deviation, hull-pier clearance and rudder deviation is a linear map of W -> closed-form standard
   deviations, contact probabilities, quantiles. Validated against nonlinear MC (diag_linear.py):
   P(contact) 0.40 vs 0.40, 0.63 vs 0.70, 0.32 vs 0.40 (n = 10 each), exact scale/direction-only
   cases; deviates only where the rudder saturates.
2. **Causal current-feedback policy** (policyopt.py): delta = d_k - K_k e + L_k W_hat, L causal
   (stations already passed), W_hat = W + measurement noise. In innovation form M = L R
   (C + eta^2 I = R R', Cholesky in station order, same causal support) every standard deviation is
   a Euclidean norm of an affine function of M -> the risk-calibrated margin
   max_M min_i (c_i - z sigma_i(M)) s.t. rudder chance constraints |d_k| + z_d sigma_dk(M) <= 35 deg
   is a second-order cone program (Clarabel). Contains the TV-LQR (M = 0), so the optimum never has
   a smaller risk-calibrated margin (in the linear model); with full memory it is the best causal
   linear policy of the measured current. Without measurement noise the optimum is degenerate
   (exact cancellation); including eta (0.025 m/s per station) regularises it.
3. **Joint plan + policy by sequential convex programming** (rcp.py): decision = nominal rudder
   sequence (piecewise constant per station), nominal states (linearised dynamics), policy M,
   margin t. Clearance items = signed hull-pier distances at sub-stations near piers, linearised in
   (n, psi); nominal rudder <= 20 deg, rate <= 0.5 x gear rate, banks, heading limits, trust region;
   rudder-effort regularisation removes the non-uniqueness. Two phases: nominal max-min (z = 0,
   ~5 s, 5-6 iterations) then risk-calibrated with policy (z = 2, ~6 iterations x 17 s).
   Closed-loop re-simulation of each step; acceptance by actual/predicted merit ratio.
4. **Execution** (trackers.PolicyTracker): TV-LQR on the plan + L_k W_hat; W_hat from the measured
   current (true field + white noise 0.07 m/s per 0.5 s sample) averaged per station window.

## 4. First results (GMS, D = 3L, Delta = 0.5L, W = 4B, v1 uncertainty model)
- Nominal SCP (z = 0) vs v1 multistart NLP: 12.70 vs 12.02 m (still), 10.41 vs 9.90 m (down +0.4),
  in 5 s, from a simple ILOS initial guess.
- v1 plan + optimised policy, nonlinear MC (20 paired runs): contacts 9 -> 2 (down), 14 -> 4 (up),
  10 -> 0 (still); median min clearance 0.9 -> 6.2, 0.0 -> 4.3, 0.5 -> 8.3 m.
- Joint RCP (down +0.4): risk margin (z = 2) 5.2 m with nominal clearance 6.9 m (the plan gives up
  3.5 m of nominal clearance to reduce dispersion), predicted P(contact) ~0.

## 5. Evaluation plan (paper)
Baselines: ILOS path following (practice-like), V1 (nominal plan + TV-LQR), V1-RH (re-planning),
stiff TV-LQR, LQI; ablations: V1+policy, RCP without policy (chance-constrained plan with fixed
TV-LQR), RCP0 (nominal SCP), z in {1, 2, 3}. Metrics: contact probability (Clopper-Pearson),
clearance quantiles, rudder use, CPU; calibration of predicted risk. Scenes: synthetic consecutive
openings (two hulls, spacing, offset, current), St. Louis (three surveys; realistic mismatch: plan
with one survey, sail in another). Robustness: measurement noise, mis-specified error model.

## 6. Error model (decision 2026-12-17)
Main model: squared-exponential field, independent earth components, sd 0.15 m/s, ell = 50 m
(correlation e^-1 at 71 m, as the survey residuals), + speed scale 10 % and direction 3 deg; truth
realisations by 64 random Fourier features (uncertainty.PerturbedCurrent(spectrum="se")); planner model
stochlin.CurrentErrorModel(kind="se_iso"). The v1 band-limited field (oscillating correlation) is a
mis-specified alternative: a policy optimised for it exploits its oscillation and transfers poorly to
a monotone field (dev_se.yaml). Robustness truths: field 0.5x/2x, ell 25/100 m, band-limited 300 m,
scale 20 %, current sensor 0.15/0.30 m/s.

## 7. Revision after the critical review (2026-12-17, supersedes sections 4-6 where they differ)
- Error model (section 6 superseded): calibrated relative model, along 8.2 % / across 4.1 % of the current speed,
  isotropic squared-exponential ell = 28 m (adjacent transects 80 m apart are uncorrelated; the 60-80 m along-channel
  e-folding of section 1 was an interpolation artefact), direction 2.3 deg, speed scale 10 % (assumed), floor
  0.02 m/s. The earlier 0.15 m/s field overstated cross-channel errors 2-3 times.
- Positioning: the machinery is that of covariance steering through Gaussian random fields (Ridderhof & Tsiotras,
  JGCD 2022). Specific to RCP: feedback on the noisy measured current (GNSS - log), hull-pier clearance outputs,
  survey-calibrated errors, the bridge-passage problem. Convexity of the policy problem: affine closed loop
  (purified outputs / disturbance feedback); Proposition 2 is a variance decomposition (prescient bound).
- Competitors with the same information: LQG (H2 current feedback), RH-CE (certainty-equivalent NMPC with a GP
  current estimate), HFB (risk-optimal feedback on purified state history, no current sensor). Ablation POL0
  (two-step). Rudder reserve z_d = 3 for all optimised policies (passage-level saturation).
- Development evidence (GMS, 30 paired runs, before the z_d / POL0 fixes): LQG ~ RCP << V1; HFB fragile in the
  nonlinear simulation (rudder saturation; 7-13/20 failures in every robustness truth); POL with z_d = 2 saturates.
  The decisive element is the measured-current information; the risk objective and the joint design add less.
