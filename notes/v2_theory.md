# v2 theory — how a current acts on the passage of consecutive bridge openings

Status: working derivation (2026-12-16), to be tested against the optimal-control results.
Notation: ship length L, beam B; speed through water U (fixed propeller); along-channel current
U_c (> 0 following = downbound, < 0 opposing = upbound); cross-channel current V_x; ground speed
along the channel U_g = U + U_c (small angles); opening (gate) width W, pier length p (along the
channel); spacing of the two bridge axes D; lateral offset of the opening centres Delta.

## 1. Galilean decomposition (exact for a uniform current)

Hydrodynamic forces depend on the water-relative velocities nu_r = (u_r, v_r, r) and the rudder
angle. For an irrotational, constant current the rigid-body terms satisfy
M_RB nu_dot + C_RB(nu) nu = M_RB nu_r_dot + C_RB(nu_r) nu_r (Fossen 2011, Property 8.1), so nu_r
obeys the still-water equations. In our implementation the only current term in the dynamics is
the encountered-current rate a_c = R^T (grad V_c) p_dot, which vanishes for a uniform current.

**Proposition 1.** For a uniform current V_c and any rudder history delta(t), the heading psi(t)
and the water-relative velocities nu_r(t) are those of still water, and the ground position is
p(t) = p_w(t) + V_c t with p_w the still-water position.

Equivalently, passing fixed piers in a uniform current = passing piers that drift at -V_c in
still water. Three consequences:

**(a) Time compression.** Manoeuvre durations do not depend on the current; the ground distance
covered by a manoeuvre of duration tau is D_w + U_c tau (D_w: its still-water distance). Two
openings a distance D apart leave the ship D/U_g of time between them.

**(b) Crab decomposition.** Let the water-relative velocity make an angle alpha with the channel
axis and let beta_w be the hydrodynamic drift (psi = alpha + beta_w). The ground course chi obeys
tan chi = (U sin alpha + V_x) / (U cos alpha + U_c). The hull-to-track skew beta_g = psi - chi is,
to first order in the angles,

    beta_g  ~=  beta_w  +  (U_c / U) chi  -  V_x / U .

Three crab contributions: hydrodynamic drift while turning (beta_w), **repositioning crab**
(U_c/U) chi — present whenever the ship's ground track is oblique to an along-channel current —
and static crab -V_x/U (the only one in design codes: B + L sin(beta)).
Derivation: chi ~= (U alpha + V_x)/U_g, so alpha ~= (chi U_g - V_x)/U and
beta_g = beta_w + alpha - chi = beta_w + chi U_c/U - V_x/U.

**(c) Swept width at a thin gate** crossed on a straight course chi:
w = (B cos beta_g + L |sin beta_g|)/cos chi ~= B + L |beta_g|.
In still water an oblique crossing costs only B (1/cos chi - 1); in a current of either sign it
costs about L |U_c/U| |chi| — for a slender hull (L/B ~ 11 for the GMS) this is large.

## 2. Consequences for consecutive openings (hypotheses to test)

- T1 (asymmetry). Downbound passages have less time (U_g larger) to shift laterally by Delta, so
  the ship must cross the openings more obliquely and with more yaw; every degree of oblique
  crossing costs L|U_c|/U of width. Upbound passages gain time, which can outweigh their crab.
- T2 (non-monotonic opposing current) — REFUTED by the GMS test (research log, 2026-12-16 #3):
  the margin increases monotonically with opposing current (to U_c/U = -0.72) because the extra
  time lets the ship cross straight (chi ~ 0), so the crab costs nothing. Revised statement: the
  repositioning crab is a penalty on oblique crossings, which are forced only when time is short;
  it therefore amplifies the downbound loss and is inactive upbound.
- T3 (decoupling). When D/U_g exceeds the ship's repositioning time for Delta (computed in still
  water, current-free), the openings decouple: m* = m0 = (W - B)/2 (aligned crossing, no crab).
  Full-margin threshold: D - (L + p) >= D_w(Delta) + U_c t_S(Delta), with t_S the minimum time
  from steady straight motion to steady straight motion shifted by Delta (experiments/v2/
  repositioning_time.py). Near the threshold the loss is very small (tiny yaw in the gates buys
  much time), so the practically relevant onset is earlier — to be characterised numerically.
- T4 (look-ahead). Any navigator (pilot, receding-horizon planner) that first accounts for the
  second opening at a distance H ahead has H/U_g of time to reposition. Prediction: the
  horizon needed for near-optimal margins scales with U_g, i.e. is current-dependent, and is of
  the order of the repositioning distance D_w(Delta) + U_c t_S(Delta).
- T5 (codes). GB 50139 spaces adjacent bridge axes by "fleet length + 5 min of downstream
  travel", i.e. L + U_g tau_code with a fixed tau_code = 300 s: the structure L + U_g tau matches
  Proposition 1 (time between openings), but tau should depend on the offset Delta, the slack
  W - B and the manoeuvring ability. Length-only rules (RVW >= 3L, AASHTO/USCG "far enough apart
  to become properly aligned") miss the current dependence altogether.

## 3. Numbers (experiments/v2/repositioning_time.py, rudder <= 20 deg, still water)

GMS (L = 105 m, B = 9.5 m, U = 2.78 m/s, h = 10 m): steady 20 deg turn r = 0.72 deg/s,
R = 137 m (1.30 L), speed loss 38 %, drift 14 deg, T ~ 31 s.
t_S(Delta) = 111, 143, 175, 198, 217, 247 s for Delta = 0.1, 0.25, 0.5, 0.75, 1, 1.5 L
(water distance 2.9 - 5.6 L).
KVLCC2-form (L = 200 m, U = 4 m/s): R = 1.93 L, T ~ 37 s; t_S = 194 ... 441 s (3.8 - 7.8 L).
The naive closed form 2T + 2 sqrt(Delta R)/U underestimates t_S by 20 - 45 % (speed loss in the
turn and the counter-rudder phase needed to end in straight motion).

## 3b. Verified so far
- Crab decomposition beta_g = beta_w + (U_c/U) chi on optimal trajectories: corr 0.998, mean
  error 0.05 deg, max 0.67 deg (54 crossings, GMS).
- Time compression alone predicts downbound margins within 0.05 m for D >= 4L (Delta = 0.5L).

## 4. Open questions
- Does the reduced kinematic picture (time + crab) predict the optimal margins quantitatively?
- Non-uniform current (shear between bridges): heading realignment needed even for Delta = 0.
- Rigorous necessary conditions (outer bound with yaw inertia) to prove coupling losses.
