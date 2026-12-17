"""V2 experiment C - St. Louis harbour (four bridges, measured currents): risk-calibrated passage
planning (RCP) vs baselines with REAL current mismatch.

Real geometry (USACE IENC U37UM155: MLK, Eads, Poplar Street, MacArthur; official sailing line) and
the three USGS depth-averaged ADCP surveys at the Poplar Street/MacArthur pair (May 2016, Aug 2020,
May 2024), extended along the channel (bridgenav.site_stlouis). GMS inland motor vessel.

Two kinds of truth (case key `prior`):
  prior == survey  the navigator knows the field of the day (statistical perturbation, key `unc`,
                   uncertainty.PerturbedCurrent; paired Monte Carlo seeds);
  prior != survey  the navigator plans with ANOTHER survey, scaled to the mean speed of the true one
                   (known discharge), and sails in the true survey's field: the mismatch is the real
                   survey-to-survey change of the flow pattern (only sensor noise is random).
Methods (plans cached in <out>/plans): ILOS (integral LOS on the official sailing line), V1 (v1 joint
plan + TV-LQR), RCP0 (new planner, nominal phase), CCP (chance-constrained plan, fixed TV-LQR),
RCP (risk-calibrated plan + current-feedback policy; block policy, key `block`).

Usage:
  python experiments/v2/run_rcp_site.py --config experiments/configs/v2/rcp_site.yaml --out results/v2/rcp_site --workers 32
"""
import hashlib
import json
import math
import os
import sys
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

import bridgenav.site_stlouis as site_stlouis  # noqa: E402
from bridgenav import runner  # noqa: E402
from run_rcp_bench import NOISE, UNC0, error_model, cached_plan  # noqa: E402

site_stlouis.SURVEYS.setdefault("2016", "data/usgs_stl_2016")
# mean along-channel speed of each survey in the reach covered by all three (m/s), from
# experiments/v2/calib_current_uncertainty.py (results/v2/calib_current.json)
MEAN_SPEED = {"2016": 1.5454, "2020": 1.2084, "2024": 1.9010}


def scenes(c):
    from bridgenav.vessels import gms
    from bridgenav.site_stlouis import build_stlouis
    d = int(c.get("direction", 1))
    truth, x0, meta, _ = build_stlouis(ROOT, gms(), direction=d, survey=str(c["survey"]), scale=float(c.get("scale", 1.0)))
    prior = str(c.get("prior") or c["survey"])
    if prior != str(c["survey"]):
        f = float(c.get("scale", 1.0)) * MEAN_SPEED[str(c["survey"])] / MEAN_SPEED[prior]
        plan_sc, _, _, _ = build_stlouis(ROOT, gms(), direction=d, survey=prior, scale=f)
    else:
        plan_sc = truth
    return truth, plan_sc, x0, meta


def plan_key(c):
    keys = ("survey", "prior", "scale", "direction", "method", "plan_unc", "unc", "sensor_sd", "z", "block", "ds")
    return hashlib.sha1(json.dumps({k: c.get(k) for k in keys}, sort_keys=True, default=str).encode()).hexdigest()[:16]


def compute_plan(c, sc, x0):
    from bridgenav.v2tools import plan_joint_v2
    from bridgenav import stochlin as sl
    from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
    m = c["method"]
    ds = float(c.get("ds", 15.0))
    em = error_model(c.get("plan_unc") or c.get("unc"))
    eta = float(c.get("sensor_sd", 0.07)) / math.sqrt(float(c.get("samples_per_station", 8.0)))
    t0 = time.time()
    if m == "V1":
        pl, b1, plan, info = plan_joint_v2(sc, x0, ds=ds, wall=float(c.get("wall", 900.0)))
        rec = dict(kind="v1", X=None if plan is None else plan.X, s=None if plan is None else plan.s,
                   U=None if plan is None else plan.U, info=dict(info), cpu_plan=time.time() - t0)
        if plan is not None:
            lm = sl.linearize(pl, plan)
            cs = sl.clearance_sensitivities(pl, plan)
            K, _ = sl.tracker_gains(pl, plan, lm)
            T0, U0, Sn, Su = sl.propagate(lm, K, noise=NOISE)
            cm = sl.linear_mc(T0, cs, em.cov(lm.P, lm.Vnom))[0]
            rec["pred"] = dict(p_contact=float(np.mean(cm <= 0)), q05=float(np.percentile(cm, 5)),
                               q50=float(np.percentile(cm, 50)))
        return rec
    cfg = RCPConfig(ds=ds, z=0.0 if m == "RCP0" else float(c.get("z", 2.0)), policy=(m == "RCP"), eta=eta,
                    block=int(c.get("block", 3)), iters=int(c.get("iters", 10)))
    rp = RiskCalibratedPlanner(sc, em, cfg)
    res = rp.solve(x0)
    p = res["plan"]
    if m == "RCP0":
        rp.cfg.z = 2.0
    cm = rp.predicted_risk(res)
    return dict(kind="rcp", X=p.X, s=p.s, U=p.U, L=rp.station_policy(res) if m == "RCP" else None,
                info=dict(margin=p.margin, risk_margin=p.info.get("risk_margin"), cpu_nominal=res["cpu_nominal"],
                          max_rudder_sd_deg=p.info.get("max_rudder_sd_deg")),
                cpu_plan=res["cpu"], pred=dict(p_contact=float(np.mean(cm <= 0)), q05=float(np.percentile(cm, 5)),
                                               q50=float(np.percentile(cm, 50))))


def run_case(c):
    from bridgenav.planner import PassagePlanner, PlanResult
    from bridgenav.closedloop import PlanTracker, ILOSFollower
    from bridgenav.trackers import PolicyTracker
    from bridgenav.experiment import run_closed_loop
    out_dir = Path(os.environ.get("RCP_OUT", "results/v2/rcp_site"))
    truth, plan_sc, x0, meta = scenes(c)
    m = c["method"]
    ds = float(c.get("ds", 15.0))
    rec, cached = None, None
    if m == "ILOS":
        fac = lambda: ILOSFollower(truth.vessel, truth.path)          # noqa: E731
    else:
        rec, cached = cached_plan(out_dir / "plans" / f"{m}_{plan_key(c)}.pkl", lambda: compute_plan(c, plan_sc, x0))
        if rec.get("X") is None:
            return dict(meta=meta, status="no plan", plan={k: v for k, v in rec.items() if k not in ("X", "s", "U", "L")})
        pl = PassagePlanner(plan_sc, ds=ds)
        plan = PlanResult(ok=True, status=m, margin=float("nan"), s=rec["s"], X=rec["X"], U=rec["U"],
                          xy=np.array([pl.pos(rec["X"][k], rec["s"][k]) for k in range(len(rec["s"]))]),
                          solve_time=0.0, n_iter=0)
        if m == "V1":
            fac = lambda: PlanTracker(pl, plan)                         # noqa: E731
        else:
            L = rec.get("L")
            if L is None:
                L = np.zeros((pl.N, 2 * (pl.N + 1)))
            sensor_sd = float(c.get("sensor_sd", 0.07))
            fac = lambda L=L, sensor_sd=sensor_sd: PolicyTracker(pl, plan, L, sensor_sd=sensor_sd, hold_rudder=True)   # noqa: E731
    unc = dict(UNC0, **(c.get("unc") or {}))
    n_mc = int(c.get("n_mc", 20))
    base = int(c.get("seed_base", 0))
    key = f"{c['survey']}|{c.get('prior')}|{c.get('scale')}|{c.get('direction')}"
    res = dict(meta={k: v for k, v in meta.items() if k != "openings"}, openings=meta.get("openings"),
               plan=None if rec is None else {k: v for k, v in rec.items() if k not in ("X", "s", "U", "L")},
               plan_cached=cached, runs=[])
    if base == 0:
        r = run_closed_loop(truth, fac(), noise=None)
        res["nominal"] = dict(clr=r["min_clearance"], contact=r["contact"], ground=r["grounding"],
                              bank=r["min_bank_clearance"], max_rudder=r["max_rudder_deg"], time=r["time"])
    for k in range(base, base + n_mc):
        seed = zlib.crc32(f"{key}|{k}".encode()) & 0x7FFFFFFF
        r = run_closed_loop(truth, fac(), mc_seed=seed, unc=unc, noise=NOISE)
        res["runs"].append([k, round(r["min_clearance"], 3), int(r["contact"]), int(r["grounding"]),
                            round(r["min_bank_clearance"], 2), round(r["max_rudder_deg"], 2), round(r["time"], 1),
                            int(r["finished"])])
    res["run_fields"] = ["k", "clr", "contact", "grounding", "bank", "max_rudder", "time", "finished"]
    return res


def cost(c):
    return {"V1": 6.0, "RCP": 4.0, "CCP": 2.0}.get(c.get("method"), 1.0) * int(c.get("n_mc", 20)) / 20.0


if __name__ == "__main__":
    if "--out" in sys.argv:
        os.environ["RCP_OUT"] = sys.argv[sys.argv.index("--out") + 1]
    runner.main(run_case, __doc__, cost=cost)
