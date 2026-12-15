"""E01 (exploratory): minimum advance needed for a lateral shift Delta, ending aligned and steady.

Optimal control with the full MMG model (KVLCC2 hull, full scale, deep water, no current).
Decision: rudder rate (|d delta/dt| <= 2.32 deg/s, |delta| <= 35 deg); propeller rps fixed at the
self-propulsion value of the approach speed. Terminal: y = Delta, psi = 0, r = 0, v = 0, delta = 0.
Objective: minimise the advance x(T) (free final time).
Prints the minimal advance / L versus Delta / L, to test the scaling Delta ~ c * D_eff^2 / L.
"""
import math
import sys
from pathlib import Path

import casadi as ca
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from bridgenav.mmg import KVLCC2_MODEL, accelerations, propeller_rps_for_speed  # noqa: E402
from dataclasses import replace  # noqa: E402

L = 200.0
p = replace(KVLCC2_MODEL.scaled(L, rho=1000.0, delta_rate_max_deg=2.32), R0_=0.0085, wP0=0.35)
U0 = 4.0  # m/s through water (~7.8 kn)
n0 = propeller_rps_for_speed(p, U0)


def rhs(xs, ud):
    x, y, psi, u, v, r, d = [xs[i] for i in range(7)]
    udot, vdot, rdot = accelerations(p, u, v, r, d, n0, M=ca)
    return ca.vertcat(u * ca.cos(psi) - v * ca.sin(psi), u * ca.sin(psi) + v * ca.cos(psi), r,
                      udot, vdot, rdot, ud)


xs = ca.MX.sym("x", 7)
us = ca.MX.sym("u", 1)
h = ca.MX.sym("h")
k1 = rhs(xs, us)
k2 = rhs(xs + h / 2 * k1, us)
k3 = rhs(xs + h / 2 * k2, us)
k4 = rhs(xs + h * k3, us)
F = ca.Function("F", [xs, us, h], [xs + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)])


def solve(Delta, N=80, T_guess=None, x_guess=None):
    opti = ca.Opti()
    X = opti.variable(7, N + 1)
    Ud = opti.variable(1, N)
    T = opti.variable()
    hstep = T / N
    for k in range(N):
        opti.subject_to(X[:, k + 1] == F(X[:, k], Ud[:, k], hstep))
    opti.subject_to(X[:, 0] == ca.DM([0, 0, 0, U0, 0, 0, 0]))
    opti.subject_to(X[1, N] == Delta)
    opti.subject_to(X[2, N] == 0)
    opti.subject_to(X[4, N] == 0)
    opti.subject_to(X[5, N] == 0)
    opti.subject_to(X[6, N] == 0)
    opti.subject_to(opti.bounded(-p.delta_max, X[6, :], p.delta_max))
    opti.subject_to(opti.bounded(-p.delta_rate_max, Ud, p.delta_rate_max))
    opti.subject_to(opti.bounded(5.0, T, 2000.0))
    opti.minimize(X[0, N] + 1e-3 * ca.sumsqr(Ud) * 1e3)
    Tg = T_guess if T_guess is not None else 3 * L / U0
    opti.set_initial(T, Tg)
    if x_guess is not None:
        opti.set_initial(X, x_guess)
    else:
        tt = np.linspace(0, 1, N + 1)
        xg = np.zeros((7, N + 1))
        xg[0] = U0 * Tg * tt
        xg[1] = Delta * (3 * tt ** 2 - 2 * tt ** 3)
        xg[3] = U0
        opti.set_initial(X, xg)
    opti.solver("ipopt", {"print_time": False}, {"print_level": 0, "max_iter": 3000, "tol": 1e-7})
    try:
        sol = opti.solve()
        return sol.value(X[0, N]), sol.value(T), sol.value(X), True
    except RuntimeError:
        return opti.debug.value(X[0, N]), opti.debug.value(T), opti.debug.value(X), False


print(f"L={L} m, B={p.B:.1f} m, U0={U0} m/s, n0={n0:.3f} rps")
rows = []
prev = None
for D_L in [0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5]:
    Delta = D_L * L
    adv, T, Xs, ok = solve(Delta, x_guess=None)
    psi_max = math.degrees(np.max(np.abs(Xs[2])))
    rows.append((D_L, adv / L, T, ok, psi_max))
    print(f"Delta/L={D_L:5.2f}: min advance/L={adv / L:6.3f}, T={T:7.1f} s, max heading dev"
          f"={psi_max:5.1f} deg, converged={ok}")
rows = np.array(rows, float)
# fit Delta/L = c * (adv/L)^a
ok = rows[:, 3] > 0.5
a, logc = np.polyfit(np.log(rows[ok, 1]), np.log(rows[ok, 0]), 1)
print(f"power-law fit: Delta/L ~= {math.exp(logc):.4f} * (advance/L)^{a:.2f}")
