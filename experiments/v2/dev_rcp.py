"""Development run of the risk-calibrated passage planner (RCP) on the diagnosis configurations."""
import argparse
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
    from bridgenav import stochlin as sl
    from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
    ap = argparse.ArgumentParser()
    ap.add_argument("--uc", type=float, default=0.0)
    ap.add_argument("--z", type=float, default=2.0)
    ap.add_argument("--nopolicy", action="store_true")
    ap.add_argument("--iters", type=int, default=12)
    a = ap.parse_args()
    c = dict(vessel="gms", off_L=0.5, width_B=4.0, approach_L=6.0, exit_L=4.0, pier_lat=12.0, pier_long=25.0, D_L=3.0, Uc_U=a.uc)
    sc, x0, meta = build_case(c)
    em = sl.CurrentErrorModel(kind="fourier", ell=300.0, sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15)
    cfg = RCPConfig(z=a.z, policy=not a.nopolicy, iters=a.iters)
    t0 = time.time()
    rp = RiskCalibratedPlanner(sc, em, cfg)
    res = rp.solve(x0, log=print)
    cmin = rp.predicted_risk(res)
    p = res["plan"]
    print(f"done in {time.time() - t0:.0f} s: nominal min clearance {p.margin:.2f} m, risk margin {p.info['risk_margin']:.2f} m, "
          f"max rudder sd {p.info['max_rudder_sd_deg']:.1f} deg; predicted P(contact) {np.mean(cmin <= 0):.3f}, "
          f"p10 {np.percentile(cmin, 10):.2f}; max |n| {np.abs(p.X[:, 0]).max():.1f} m, max |psi| {math.degrees(np.abs(p.X[:, 1]).max()):.1f} deg")
    np.savez(f"results/v2/dev_rcp_{a.uc:+.1f}_{'nopol' if a.nopolicy else 'pol'}.npz", X=p.X, s=p.s, L=res["L"] if res["L"] is not None else 0)


if __name__ == "__main__":
    main()
