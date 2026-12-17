"""Anatomy of closed-loop failures under current uncertainty (diagnosis, small).

For one configuration and the v1 plan + tracker, simulate perturbed runs and decompose the state
at the critical bridge axis: lateral error to the plan, heading error, crab change predicted by the
local current error (-dV_n/U), and the history of the unexpected cross-current along the last
400 m before the bridge (mean and its value at the bridge).

Usage: python experiments/v2/diag_failures.py --Uc 0.4 --D 3 --seeds 12
"""
import argparse
import math
import sys
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))


def main():
    from run_spacing import build_case
    from bridgenav.v2tools import plan_joint_v2
    from bridgenav.closedloop import PlanTracker, simulate
    from bridgenav.uncertainty import PerturbedCurrent
    ap = argparse.ArgumentParser()
    ap.add_argument("--Uc", type=float, default=0.4)
    ap.add_argument("--D", type=float, default=3.0)
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--variant", default="field")
    ap.add_argument("--spectrum", default="se", help="se (calibrated, ell 50 m) or band (v1, ell 300 m)")
    a = ap.parse_args()
    unc = {"field": dict(sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.15),
           "all": dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15)}[a.variant]
    unc = dict(unc, **(dict(spectrum="se", K=64, ell=50.0) if a.spectrum == "se" else dict(ell=300.0)))
    c = dict(vessel="gms", D_L=a.D, off_L=0.5, width_B=4.0, Uc_U=a.Uc, approach_L=6.0, exit_L=4.0,
             pier_lat=12.0, pier_long=25.0)
    sc, x0, meta = build_case(c)
    pl, b1, plan, info = plan_joint_v2(sc, x0)
    v = sc.vessel
    gates = [(meta["s_b1"], 0.0), (meta["s_b2"], meta["off"])]
    print(f"plan margin {info['exec_margin']:.2f} m; gates at s = {gates[0][0]:.0f}, {gates[1][0]:.0f}")
    for k in range(a.seeds):
        sd = zlib.crc32(f"{c['D_L']}|{c['Uc_U']}|{k}".encode()) & 0x7FFFFFFF
        rng = np.random.default_rng(sd)
        cur = PerturbedCurrent(sc.current, rng, **unc)
        xs = np.array([0.0, 0.0, 0.0, v.U0, 0.0, 0.0, 0.0])
        px, py = sc.path.to_xy(sc.s0, 0.0)
        xs[0], xs[1] = float(np.ravel(px)[0]), float(np.ravel(py)[0])
        r = simulate(v, xs, PlanTracker(pl, plan), sc.piers, sc.path, (sc.s1 or sc.path.length) - 5.0,
                     current=cur, T_max=6000.0, dt=0.5, noise=dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01)),
                     rng=rng, bank_left=sc.bank_left, bank_right=sc.bank_right)
        X = r.X
        S, N = [], []
        for st in X:
            s_, n_ = sc.path.project(st[0], st[1])
            S.append(s_)
            N.append(n_)
        S, N = np.array(S), np.array(N)
        rows = []
        for (sg, nc) in gates:
            i = int(np.argmin(np.abs(S - sg)))
            nref = float(np.interp(sg, plan.s, plan.X[:, 0]))
            pref = float(np.interp(sg, plan.s, plan.X[:, 1]))
            dn = N[i] - nref
            dpsi = math.degrees(X[i, 2] - pref)
            # unexpected cross-current (perturbed minus nominal), normal to the path (straight, along x)
            win = (S > sg - 400.0) & (S <= sg)
            dvn = []
            for j in np.where(win)[0]:
                vp = cur.velocity(X[j, 0], X[j, 1])
                vn = sc.current.velocity(X[j, 0], X[j, 1]) if sc.current is not None else (0.0, 0.0)
                dvn.append(vp[1] - vn[1])
            dvn = np.array(dvn) if dvn else np.array([0.0])
            rows.append(f"dn={dn:+6.1f} m dpsi={dpsi:+5.1f} deg dVn(bridge)={dvn[-1]:+.2f} mean400={dvn.mean():+.2f} m/s "
                        f"(crab {-math.degrees(math.asin(np.clip(dvn[-1] / v.U0, -1, 1))):+.1f} deg)")
        print(f"seed {k:2d} clr {r.min_clearance:6.2f} contact {str(r.contact):5s} | B1: {rows[0]} | B2: {rows[1]}")


if __name__ == "__main__":
    main()
