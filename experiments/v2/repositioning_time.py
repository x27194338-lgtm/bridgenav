"""Minimum repositioning time t_S(dy, dpsi) of a vessel in its own water frame.

t_S is the shortest time in which the ship, starting in steady straight motion, can shift its
midship laterally by dy and change heading by dpsi, ending again in straight motion (v = r = 0,
rudder amidships), with |delta| <= delta_max and |delta_dot| <= the rudder rate limit.

In a uniform current the water frame is inertial, so t_S does not depend on the current; the
ground distance needed for the manoeuvre is U_g * t_S (Galilean argument, see notes/v2_theory.md).

Usage:  python experiments/v2/repositioning_time.py [--vessel gms|kvlcc2] [--delta 20]
"""
import argparse
import json
import math
import sys
from pathlib import Path

import casadi as ca
import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from bridgenav.experiment import make_vessel  # noqa: E402


def _rhs(v, X, U, depth):
    x, y, psi, u, vv, r, d = [X[i] for i in range(7)]
    udot, vdot, rdot = v.acc(u, vv, r, d, (0.0, 0.0), depth=depth, M=ca)
    return ca.vertcat(u * ca.cos(psi) - vv * ca.sin(psi), u * ca.sin(psi) + vv * ca.cos(psi), r,
                      udot, vdot, rdot, U[0])


def steady_state(v, depth, delta, T=1500.0, dt=0.5):
    """Constant-rudder response from straight motion (rudder moved at its rate limit)."""
    X = np.array([0.0, 0.0, 0.0, v.U0, 0.0, 0.0, 0.0])
    Xs, Ts = [X.copy()], [0.0]
    rate = v.delta_rate_max
    for k in range(int(T / dt)):
        dcmd = float(np.clip(delta - X[6], -rate * dt, rate * dt)) / dt
        # RK4 in numpy
        def g(Z):
            x, y, psi, u, vv, r, d = Z
            ud, vd, rd = v.acc(u, vv, r, d, (0.0, 0.0), depth=depth)
            return np.array([u * math.cos(psi) - vv * math.sin(psi), u * math.sin(psi) + vv * math.cos(psi),
                             r, ud, vd, rd, dcmd])
        k1 = g(X); k2 = g(X + dt / 2 * k1); k3 = g(X + dt / 2 * k2); k4 = g(X + dt * k3)
        X = X + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        Xs.append(X.copy()); Ts.append((k + 1) * dt)
    Xs, Ts = np.array(Xs), np.array(Ts)
    r_ss = float(Xs[-1, 5]); U_ss = float(math.hypot(Xs[-1, 3], Xs[-1, 4]))
    i63 = int(np.argmax(np.abs(Xs[:, 5]) >= 0.632 * abs(r_ss)))
    t_full = abs(delta) / rate
    return dict(r_ss=r_ss, U_ss=U_ss, R=U_ss / abs(r_ss), T63=float(Ts[i63]), T_nomoto=float(Ts[i63] - t_full / 2),
                beta_ss_deg=float(math.degrees(math.atan2(-Xs[-1, 4], Xs[-1, 3]))),
                rdot_max=float(np.max(np.abs(np.diff(Xs[:, 5]) / dt))))


def min_time(v, depth, dy, dpsi=0.0, delta_max=math.radians(20.0), N=80, T_guess=None):
    opti = ca.Opti()
    X = opti.variable(7, N + 1)
    U = opti.variable(1, N)
    Tf = opti.variable()
    dt = Tf / N
    for k in range(N):
        xk, uk = X[:, k], U[:, k]
        k1 = _rhs(v, xk, uk, depth); k2 = _rhs(v, xk + dt / 2 * k1, uk, depth)
        k3 = _rhs(v, xk + dt / 2 * k2, uk, depth); k4 = _rhs(v, xk + dt * k3, uk, depth)
        opti.subject_to(X[:, k + 1] == xk + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4))
    opti.subject_to(X[:, 0] == ca.DM([0.0, 0.0, 0.0, v.U0, 0.0, 0.0, 0.0]))
    opti.subject_to(X[1, N] == dy)
    opti.subject_to(X[2, N] == dpsi)
    opti.subject_to(X[4, N] == 0.0)
    opti.subject_to(X[5, N] == 0.0)
    opti.subject_to(X[6, N] == 0.0)
    opti.subject_to(opti.bounded(-delta_max, X[6, :], delta_max))
    opti.subject_to(opti.bounded(-v.delta_rate_max, U, v.delta_rate_max))
    opti.subject_to(opti.bounded(5.0, Tf, 2000.0))
    Tg = T_guess or (60.0 + 4.0 * math.sqrt(abs(dy) * 10 * v.L) / v.U0)
    opti.set_initial(Tf, Tg)
    s = np.linspace(0, 1, N + 1)
    opti.set_initial(X[0, :], v.U0 * Tg * s)
    opti.set_initial(X[1, :], dy * (3 * s ** 2 - 2 * s ** 3))
    opti.set_initial(X[3, :], v.U0)
    opti.minimize(Tf)
    opti.solver("ipopt", {"print_time": False}, {"print_level": 0, "max_iter": 3000, "tol": 1e-8,
                                                  "sb": "yes"})
    try:
        sol = opti.solve()
        ok = True
    except RuntimeError:
        sol = opti.debug
        ok = False
    Xv = np.array(sol.value(X)); Tv = float(sol.value(Tf))
    return dict(ok=ok, t_S=Tv, x_water=float(Xv[0, -1]), u_end=float(Xv[3, -1]),
                psi_peak_deg=float(np.degrees(np.max(np.abs(Xv[2])))),
                r_peak=float(np.max(np.abs(Xv[5]))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vessel", default="gms")
    ap.add_argument("--delta", type=float, default=20.0)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    cfg = {"vessel": a.vessel}
    v = make_vessel(cfg)
    depth = v.depth
    st = steady_state(v, depth, math.radians(a.delta))
    print(f"{a.vessel}: L={v.L:.1f} B={v.B:.2f} U0={v.U0:.3f}  steady turn at {a.delta:.0f} deg: "
          f"r={math.degrees(st['r_ss']):.3f} deg/s R={st['R']:.1f} m ({st['R']/v.L:.2f} L) "
          f"U_ss={st['U_ss']:.3f} T63={st['T63']:.1f}s T~{st['T_nomoto']:.1f}s beta={st['beta_ss_deg']:.1f} deg")
    rows = []
    for f in (0.1, 0.25, 0.5, 0.75, 1.0, 1.5):
        dy = f * v.L
        res = min_time(v, depth, dy, delta_max=math.radians(a.delta))
        approx = 2 * st["T_nomoto"] + 2 * math.sqrt(dy * st["R"]) / v.U0
        rows.append(dict(dy_L=f, dy=dy, **res, approx=approx))
        print(f"  dy={f:4.2f}L ({dy:6.1f} m): t_S={res['t_S']:7.1f}s ok={res['ok']} x_water={res['x_water']:7.1f} m"
              f" ({res['x_water']/v.L:4.2f} L) psi_peak={res['psi_peak_deg']:5.1f} deg  closed-form={approx:6.1f}s")
    out = dict(vessel=a.vessel, L=v.L, B=v.B, U0=v.U0, delta_deg=a.delta, steady=st, rows=rows)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
