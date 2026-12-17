"""Development check: how much can an optimised current-feedback policy reduce the closed-loop risk
predicted by the linear model, compared with the v1 TV-LQR tracker? (linear analysis only)"""
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))


def main():
    from run_spacing import build_case
    from bridgenav.v2tools import plan_joint_v2
    from bridgenav import stochlin as sl
    from bridgenav.policyopt import optimize_policy, policy_mc
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--uc", nargs="*", type=float, default=[0.4, -0.3, 0.0])
    ap.add_argument("--variant", default="all")
    ap.add_argument("--lag", type=int, default=1)
    ap.add_argument("--eta", type=float, default=0.03)
    a = ap.parse_args()
    unc = {"field": dict(sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.15),
           "all": dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15)}[a.variant]
    base = dict(vessel="gms", off_L=0.5, width_B=4.0, approach_L=6.0, exit_L=4.0, pier_lat=12.0, pier_long=25.0, D_L=3.0)
    noise = dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01))
    for uc in a.uc:
        sc, x0, meta = build_case(dict(base, Uc_U=uc))
        pl, b1, plan, info = plan_joint_v2(sc, x0)
        lm = sl.linearize(pl, plan)
        cs = sl.clearance_sensitivities(pl, plan)
        K, _ = sl.tracker_gains(pl, plan, lm)
        T0, U0, Sn, Su = sl.propagate(lm, K, noise=noise)
        em = sl.CurrentErrorModel(kind="fourier", ell=300.0, **unc)
        C = em.cov(lm.P, lm.Vnom)
        mins0, _ = sl.linear_mc(T0, cs, C)
        for z in (2.0,):
            res = optimize_policy(lm, K, cs, C, T0, Sn, Su, plan.X[:-1, 5], z=z, lag=a.lag, eta=a.eta)
            if not res.get("ok"):
                print("failed", res.get("status"))
                continue
            mins1 = policy_mc(res, cs, C, a.eta)
            print(f"Uc/U={uc:+.1f} z={z}: items {res['n_items']}, build {res['time_build']:.1f}s solve {res['time_solve']:.1f}s | "
                  f"worst c0-z*sig: LQR {res['worst0']:6.2f} -> policy {res['worst']:6.2f} | linear P(contact): "
                  f"LQR {np.mean(mins0 <= 0):.3f} -> policy {np.mean(mins1 <= 0):.3f}; p10 {np.percentile(mins0, 10):5.2f} -> "
                  f"{np.percentile(mins1, 10):5.2f}; rudder sd max {math.degrees(res['rudder_sd'].max()):.1f} deg")


if __name__ == "__main__":
    main()
