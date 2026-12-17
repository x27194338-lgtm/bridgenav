"""Development comparison (nonlinear Monte Carlo, paired seeds) on the diagnosis configurations:
  V1      v1 joint plan (multistart NLP) + TV-LQR tracker
  V1+POL  v1 plan + optimised current-feedback policy (policyopt)
  RCP0    risk-calibrated planner, nominal phase only (z = 0, no policy) + TV-LQR
  RCP     risk-calibrated plan + policy (z = 2)
"""
import argparse
import json
import math
import sys
import time
import zlib
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))
UNC = dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15)
NOISE = dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01))


def one(job):
    from run_spacing import build_case
    from bridgenav.v2tools import plan_joint_v2
    from bridgenav import stochlin as sl
    from bridgenav.policyopt import optimize_policy
    from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
    from bridgenav.closedloop import PlanTracker
    from bridgenav.trackers import PolicyTracker
    from bridgenav.experiment import run_closed_loop
    c, seeds, sensor_sd, variants = job
    sc, x0, meta = build_case(c)
    em = sl.CurrentErrorModel(kind="fourier", ell=300.0, **UNC)
    out = dict(case=c, methods={}, runs=[])
    eta = sensor_sd / math.sqrt(8.0)
    ctrls = {}
    unc = dict(UNC, ell=300.0)
    for name, kw in variants.items():
        t0 = time.time()
        rp = RiskCalibratedPlanner(sc, em, RCPConfig(eta=eta, **kw))
        r2 = rp.solve(x0)
        cm = rp.predicted_risk(r2)
        out["methods"][name] = dict(cpu=time.time() - t0, cpu_nom=r2["cpu_nominal"], margin=r2["plan"].margin,
                                    risk_margin=r2["plan"].info["risk_margin"], pred_p=float(np.mean(cm <= 0)),
                                    pred_p10=float(np.percentile(cm, 10)))
        Ls = rp.station_policy(r2)
        ctrls[name] = (lambda rp=rp, r2=r2, Ls=Ls: PolicyTracker(rp.pl, r2["plan"], Ls, sensor_sd=sensor_sd, hold_rudder=True))
    for k in range(seeds):
        sd = zlib.crc32(f"{c['D_L']}|{c['Uc_U']}|{k}".encode()) & 0x7FFFFFFF
        row = dict(seed=sd)
        for m, mk in ctrls.items():
            r = run_closed_loop(sc, mk(), mc_seed=sd, unc=unc, noise=NOISE)
            row[m] = dict(clr=r["min_clearance"], rud=r["max_rudder_deg"], gt30=r["frac_rudder_gt20"])
        out["runs"].append(row)
    # nominal (unperturbed) executions
    out["nominal"] = {}
    for m, mk in ctrls.items():
        r = run_closed_loop(sc, mk(), noise=None)
        out["nominal"][m] = r["min_clearance"]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uc", nargs="*", type=float, default=[0.4, -0.3, 0.0])
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--sensor_sd", type=float, default=0.07)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--out", default="results/v2/dev_compare.json")
    ap.add_argument("--variants", default='{"RCP": {"z": 2.0}}')
    a = ap.parse_args()
    base = dict(vessel="gms", off_L=0.5, width_B=4.0, approach_L=6.0, exit_L=4.0, pier_lat=12.0, pier_long=25.0, D_L=3.0)
    variants = json.loads(a.variants)
    jobs = [(dict(base, Uc_U=u), a.seeds, a.sensor_sd, variants) for u in a.uc]
    with Pool(a.workers) as pool:
        res = pool.map(one, jobs, chunksize=1)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    for r in res:
        print(f"\nUc/U={r['case']['Uc_U']:+.1f}: " + "; ".join(f"{m} {json.dumps({k: (round(v, 2) if isinstance(v, float) else v) for k, v in d.items()})}"
                                                       for m, d in r["methods"].items()))
        for m in r["methods"]:
            c = np.array([x[m]["clr"] for x in r["runs"]])
            print(f"  {m:7s} nominal {r['nominal'][m]:6.2f} | contacts {np.sum(c <= 0):2d}/{len(c)} p10 {np.percentile(c, 10):6.2f} "
                  f"median {np.median(c):6.2f} | max rudder {max(x[m]['rud'] for x in r['runs']):.0f}")


if __name__ == "__main__":
    main()
