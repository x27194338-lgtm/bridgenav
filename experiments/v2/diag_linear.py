"""Check the linearised stochastic model (bridgenav.stochlin) against nonlinear Monte Carlo.

For the diagnosis configurations (GMS, D = 3L, Delta = 0.5L, W = 4B; U_c/U = +0.4, -0.3, 0) and the
v1 TV-LQR tracker (and the stiff variant), predicts the distribution of the minimum hull-pier
clearance under the current-error model of the Monte Carlo (uncertainty.PerturbedCurrent) and
compares it with the nonlinear runs stored by diag_fragility.py.

Usage: python experiments/v2/diag_linear.py [--mc results/v2/diag_fragility.json ...]
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

VARIANTS = {"scale": dict(sd_scale=0.10, sd_dir_deg=0.0, sd_field=0.0),
            "direction": dict(sd_scale=0.0, sd_dir_deg=3.0, sd_field=0.0),
            "field": dict(sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.15),
            "all": dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15)}
STIFF = dict(q=(1 / 1.0 ** 2, 1 / math.radians(1) ** 2, 1 / 0.2 ** 2, 1 / math.radians(0.3) ** 2))


def main():
    from run_spacing import build_case
    from bridgenav.v2tools import plan_joint_v2
    from bridgenav import stochlin as sl
    ap = argparse.ArgumentParser()
    ap.add_argument("--mc", nargs="*", default=["results/v2/diag_fragility.json", "results/v2/diag_fragility_PS.json"])
    ap.add_argument("--uc", nargs="*", type=float, default=[0.4, -0.3, 0.0])
    a = ap.parse_args()
    mc = {}
    for f in a.mc:
        if Path(f).exists():
            for r in json.loads(Path(f).read_text()):
                mc[(r.get("tracker", "P"), r["case"]["Uc_U"], r["variant"])] = [x["clr"] for x in r["runs"]]
    base = dict(vessel="gms", off_L=0.5, width_B=4.0, approach_L=6.0, exit_L=4.0, pier_lat=12.0, pier_long=25.0, D_L=3.0)
    noise = dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01))
    for uc in a.uc:
        c = dict(base, Uc_U=uc)
        sc, x0, meta = build_case(c)
        pl, b1, plan, info = plan_joint_v2(sc, x0)
        t0 = time.time()
        lm = sl.linearize(pl, plan)
        cs = sl.clearance_sensitivities(pl, plan)
        t1 = time.time()
        print(f"\nUc/U={uc:+.1f}: plan margin {info['exec_margin']:.2f} m; N={pl.N}, {len(cs)} clearance items; "
              f"linearisation {t1 - t0:.1f} s")
        for trk, kw in (("P", {}), ("PS", STIFF)):
            K, pt = sl.tracker_gains(pl, plan, lm, **kw)
            T, U, Sn, Su = sl.propagate(lm, K, noise=noise)
            for var, unc in VARIANTS.items():
                em = sl.CurrentErrorModel(kind="fourier", ell=300.0, **unc)
                C = em.cov(lm.P, lm.Vnom)
                mins, per = sl.linear_mc(T, cs, C, n=4000)
                sdu = np.sqrt(np.array([U[k] @ C @ U[k] for k in range(len(U))]) + Su)
                obs = mc.get((trk, uc, var))
                o = ""
                if obs:
                    o = (f"| nonlinear MC n={len(obs)}: contact {np.mean(np.array(obs) <= 0):.2f} "
                         f"p10 {np.percentile(obs, 10):5.2f} med {np.median(obs):5.2f}")
                print(f"  [{trk:2s}] {var:9s} linear: P(contact) {np.mean(mins <= 0):.2f} p10 {np.percentile(mins, 10):5.2f} "
                      f"med {np.median(mins):5.2f}; rudder sd max {math.degrees(sdu.max()):4.1f} deg {o}")


if __name__ == "__main__":
    main()
