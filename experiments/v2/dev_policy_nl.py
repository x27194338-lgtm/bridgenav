"""Development check: optimised current-feedback policy vs v1 TV-LQR in NONLINEAR Monte Carlo
(same plan, same perturbed currents and sensor noise; paired seeds)."""
import argparse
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
UNC = {"field": dict(sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.15),
       "all": dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15)}
NOISE = dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01))


def one(job):
    from run_spacing import build_case
    from bridgenav.v2tools import plan_joint_v2
    from bridgenav import stochlin as sl
    from bridgenav.policyopt import optimize_policy, policy_mc
    from bridgenav.closedloop import PlanTracker
    from bridgenav.trackers import PolicyTracker
    from bridgenav.experiment import run_closed_loop
    c, variant, seeds, sensor_sd, z = job
    sc, x0, meta = build_case(c)
    pl, b1, plan, info = plan_joint_v2(sc, x0)
    lm = sl.linearize(pl, plan)
    cs = sl.clearance_sensitivities(pl, plan)
    K, _ = sl.tracker_gains(pl, plan, lm)
    T0, U0, Sn, Su = sl.propagate(lm, K, noise=NOISE)
    em = sl.CurrentErrorModel(kind="fourier", ell=300.0, **UNC[variant])
    C = em.cov(lm.P, lm.Vnom)
    spp = np.maximum(pl.ds / np.maximum(lm.sdot, 0.3) / 0.5, 1.0)
    eta = sensor_sd / math.sqrt(float(spp.min()))
    t0 = time.time()
    res = optimize_policy(lm, K, cs, C, T0, Sn, Su, plan.X[:-1, 5], z=z, eta=eta)
    t_pol = time.time() - t0
    mins0, _ = sl.linear_mc(T0, cs, C)
    mins1 = policy_mc(res, cs, C, eta)
    unc = dict(UNC[variant], ell=300.0)
    out = dict(case=c, variant=variant, z=z, eta=eta, t_policy=t_pol, lin_p0=float(np.mean(mins0 <= 0)),
               lin_p1=float(np.mean(mins1 <= 0)), runs=[])
    for k in range(seeds):
        sd = zlib.crc32(f"{c['D_L']}|{c['Uc_U']}|{k}".encode()) & 0x7FFFFFFF
        r0 = run_closed_loop(sc, PlanTracker(pl, plan), mc_seed=sd, unc=unc, noise=NOISE)
        r1 = run_closed_loop(sc, PolicyTracker(pl, plan, res["L"], sensor_sd=sensor_sd), mc_seed=sd, unc=unc, noise=NOISE)
        out["runs"].append(dict(seed=sd, clr0=r0["min_clearance"], clr1=r1["min_clearance"],
                                rud0=r0["max_rudder_deg"], rud1=r1["max_rudder_deg"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uc", nargs="*", type=float, default=[0.4, -0.3, 0.0])
    ap.add_argument("--variant", default="all")
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--sensor_sd", type=float, default=0.07)
    ap.add_argument("--z", type=float, default=2.0)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    base = dict(vessel="gms", off_L=0.5, width_B=4.0, approach_L=6.0, exit_L=4.0, pier_lat=12.0, pier_long=25.0, D_L=3.0)
    jobs = [(dict(base, Uc_U=u), a.variant, a.seeds, a.sensor_sd, a.z) for u in a.uc]
    with Pool(a.workers) as pool:
        res = pool.map(one, jobs, chunksize=1)
    import json
    Path("results/v2/dev_policy_nl.json").write_text(json.dumps(res, indent=1, default=str))
    for r in res:
        c0 = np.array([x["clr0"] for x in r["runs"]])
        c1 = np.array([x["clr1"] for x in r["runs"]])
        print(f"Uc/U={r['case']['Uc_U']:+.1f} {r['variant']} (eta {r['eta']:.3f}, policy {r['t_policy']:.0f} s) | linear P: "
              f"{r['lin_p0']:.2f} -> {r['lin_p1']:.3f} | nonlinear contacts: LQR {np.sum(c0 <= 0)}/{len(c0)} -> policy "
              f"{np.sum(c1 <= 0)}/{len(c1)}; p10 {np.percentile(c0, 10):5.2f} -> {np.percentile(c1, 10):5.2f}; median "
              f"{np.median(c0):5.2f} -> {np.median(c1):5.2f}; max rudder {max(x['rud1'] for x in r['runs']):.0f} deg")


if __name__ == "__main__":
    main()
