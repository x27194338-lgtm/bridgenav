"""Diagnosis: why are nominal max-min passage plans fragile under current uncertainty?

For a few configurations the v1 full-passage plan (best of geo/geo_crab, stage-2 executable) is
executed by the v1 TV-LQR tracker in perturbed currents with ONE uncertainty component at a time
(global speed scale, global direction, correlated local field) and with all of them, using the v1
perturbation model (src/bridgenav/uncertainty.py). Records clearance, contact, the bridge at which
the minimum occurs, and the closed-loop deviation from the plan at each bridge axis.

Usage: python experiments/v2/diag_fragility.py --out results/v2/diag_fragility.json --seeds 10 --workers 5
"""
import argparse
import json
import math
import sys
import zlib
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

VARIANTS = {"scale": dict(sd_scale=0.10, sd_dir_deg=0.0, sd_field=0.0),
            "direction": dict(sd_scale=0.0, sd_dir_deg=3.0, sd_field=0.0),
            "field": dict(sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.15),
            "all": dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15),
            # calibrated monotone field (squared exponential, ell = 50 m; see notes/v2_method.md section 6)
            "field_se": dict(sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.15, spectrum="se", K=64),
            "all_se": dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15, spectrum="se", K=64)}


def one(job):
    from run_spacing import build_case
    from bridgenav.v2tools import plan_joint_v2
    from bridgenav.closedloop import PlanTracker
    from bridgenav.trackers import PlanTrackerI, PlanTrackerCO
    import functools
    stiff = dict(q=(1 / 1.0 ** 2, 1 / math.radians(1) ** 2, 1 / 0.2 ** 2, 1 / math.radians(0.3) ** 2))
    TR = {"I": PlanTrackerI, "CO": PlanTrackerCO, "PS": functools.partial(PlanTracker, **stiff),
          "IS": functools.partial(PlanTrackerI, **stiff)}.get(job[3] if len(job) > 3 else "P", PlanTracker)
    from bridgenav.experiment import run_closed_loop
    c, variant, seeds = job[:3]
    tracker = job[3] if len(job) > 3 else "P"
    sc, x0, meta = build_case(c)
    pl, b1, plan, info = plan_joint_v2(sc, x0)
    out = dict(case=c, variant=variant, tracker=tracker, margin=info.get("margin"), exec_margin=info.get("exec_margin"), runs=[])
    if plan is None:
        return out
    nominal = run_closed_loop(sc, TR(pl, plan))
    out["nominal_clr"] = nominal["min_clearance"]
    unc = dict(VARIANTS[variant])
    unc.setdefault("ell", 50.0 if unc.get("spectrum") == "se" else 300.0)
    noise = dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01))
    for k in range(seeds):
        sd = zlib.crc32(f"{c['D_L']}|{c['Uc_U']}|{k}".encode()) & 0x7FFFFFFF   # paired across variants
        r = run_closed_loop(sc, TR(pl, plan), mc_seed=sd, unc=unc, noise=noise)
        out["runs"].append(dict(seed=sd, clr=r["min_clearance"], contact=r["contact"], max_rudder=r["max_rudder_deg"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2/diag_fragility.json")
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--tracker", default="P")
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
    a = ap.parse_args()
    base = dict(vessel="gms", off_L=0.5, width_B=4.0, approach_L=6.0, exit_L=4.0, pier_lat=12.0, pier_long=25.0)
    cfgs = [dict(base, D_L=3.0, Uc_U=0.4), dict(base, D_L=3.0, Uc_U=-0.3), dict(base, D_L=3.0, Uc_U=0.0)]
    jobs = [(c, v, a.seeds, a.tracker) for c in cfgs for v in a.variants]
    with Pool(a.workers) as pool:
        res = pool.map(one, jobs, chunksize=1)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    for r in res:
        clr = np.array([x["clr"] for x in r["runs"]]) if r["runs"] else np.array([np.nan])
        print(f"[{r.get('tracker')}] Uc/U={r['case']['Uc_U']:+.1f} {r['variant']:9s} plan {r.get('exec_margin', float('nan')):6.2f} "
              f"nominal {r.get('nominal_clr', float('nan')):6.2f} | MC contacts {sum(x['contact'] for x in r['runs'])}/"
              f"{len(r['runs'])} p10 {np.percentile(clr, 10):6.2f} median {np.median(clr):6.2f}")


if __name__ == "__main__":
    main()
