"""V2 experiment B - risk-calibrated passage planning (RCP) vs baselines, synthetic consecutive openings.

One case = (scene, method, chunk of Monte Carlo seeds). Scenes: two bridges with laterally offset
openings (experiment.build_synthetic): vessel, D_L, off_L, width_B, Uc_U (> 0 downbound).
Methods (plans are computed once per scene and method and cached in <out>/plans):
  ILOS      path following (ILOS + autopilot) through the opening centres (practice-like)
  V1        v1 joint plan (max-min clearance, multistart NLP) + TV-LQR tracker
  V1-LQI    v1 plan + TV-LQR with integral action on the lateral offset (trackers.PlanTrackerI)
  V1-STIFF  v1 plan + stiff TV-LQR (1 m, 1 deg)
  V1-RH     v1 full-look-ahead receding-horizon re-planning (nominal current) + TV-LQR
  POL       v1 plan + optimised causal current-feedback policy (policyopt)
  RCP0      new planner, nominal phase only (z = 0, no policy) + TV-LQR
  CCP       new planner with chance constraints, fixed TV-LQR feedback (z, policy off)
  RCP       new planner, risk-calibrated plan + policy (z)
Truth: uncertainty.PerturbedCurrent (keys of `unc`; default UNC0: speed scale 10 %, direction 3 deg,
squared-exponential field 0.15 m/s with ell = 50 m, calibrated on the St. Louis survey residuals); the
planner's error model `plan_unc` (default: the same statistics). Paired seeds across methods (same currents and sensor noise). Every
plan-based method also reports the risk predicted by the linear closed-loop model (calibration).

Usage:
  python experiments/v2/run_rcp_bench.py --config experiments/configs/v2/rcp_bench.yaml --out results/v2/rcp_bench --workers 32
"""
import hashlib
import json
import math
import os
import pickle
import sys
import tempfile
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

from bridgenav import runner  # noqa: E402

NOISE = dict(pos=0.5, psi=math.radians(0.2), r=math.radians(0.01))
UNC0 = dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15, ell=50.0, spectrum="se", K=64)   # calibrated: see 03_problem
STIFF = dict(q=(1 / 1.0 ** 2, 1 / math.radians(1) ** 2, 1 / 0.2 ** 2, 1 / math.radians(0.3) ** 2))
SCENE_KEYS = ("vessel", "D_L", "off_L", "width_B", "Uc_U", "approach_L", "exit_L", "pier_lat", "pier_long", "ds")


def scene_key(c):
    return json.dumps({k: c.get(k) for k in SCENE_KEYS}, sort_keys=True)


def error_model(u):
    """The planner's current-error model from an `unc` dict (keys of uncertainty.PerturbedCurrent)."""
    from bridgenav.stochlin import CurrentErrorModel
    u = dict(UNC0, **(u or {}))
    kind = "se_iso" if u.get("spectrum", "band") == "se" else "fourier"
    return CurrentErrorModel(kind=kind, sd_scale=u["sd_scale"], sd_dir_deg=u["sd_dir_deg"],
                             sd_field=u["sd_field"], ell=u["ell"])


def _atomic_pickle(obj, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".pkl", dir=str(path.parent))
    with os.fdopen(fd, "wb") as f:
        pickle.dump(obj, f)
    os.replace(tmp, path)


def compute_plan(c, sc, x0):
    """Plan record of a plan-based method (numpy only, picklable)."""
    from bridgenav.v2tools import plan_joint_v2
    from bridgenav import stochlin as sl
    from bridgenav.policyopt import optimize_policy, policy_mc
    from bridgenav.rcp import RiskCalibratedPlanner, RCPConfig
    m = c["method"]
    ds = float(c.get("ds", 15.0))
    em = error_model(c.get("plan_unc") or c.get("unc"))
    sensor_sd = float(c.get("plan_sensor_sd") or c.get("sensor_sd", 0.07))     # planner's assumption
    eta = sensor_sd / math.sqrt(float(c.get("samples_per_station", 8.0)))
    z = float(c.get("z", 2.0))
    t0 = time.time()
    if m in ("V1", "V1-STIFF", "V1-LQI", "POL"):
        pl, b1, plan, info = plan_joint_v2(sc, x0, ds=ds)
        rec = dict(kind="v1", X=None if plan is None else plan.X, s=None if plan is None else plan.s,
                   U=None if plan is None else plan.U, info=dict(info), cpu_plan=time.time() - t0)
        if plan is None:
            return rec
        lm = sl.linearize(pl, plan)
        cs = sl.clearance_sensitivities(pl, plan)
        kw = STIFF if m == "V1-STIFF" else {}
        K, _ = sl.tracker_gains(pl, plan, lm, **kw)
        T0, U0, Sn, Su = sl.propagate(lm, K, noise=NOISE)
        C = em.cov(lm.P, lm.Vnom)
        if m == "POL":
            t1 = time.time()
            pol = optimize_policy(lm, K, cs, C, T0, Sn, Su, plan.X[:-1, 5], z=z, eta=eta)
            rec["cpu_policy"] = time.time() - t1
            rec["L"] = pol["L"] if pol.get("ok") else None
            rec["policy_status"] = pol.get("status")
            cm = policy_mc(pol, cs, C, eta) if pol.get("ok") else sl.linear_mc(T0, cs, C)[0]
        else:
            cm = sl.linear_mc(T0, cs, C)[0]
        rec["pred"] = dict(p_contact=float(np.mean(cm <= 0)), q05=float(np.percentile(cm, 5)),
                           q10=float(np.percentile(cm, 10)), q50=float(np.percentile(cm, 50)))
        return rec
    if m in ("RCP0", "CCP", "RCP"):
        cfg = RCPConfig(ds=ds, z=0.0 if m == "RCP0" else z, policy=(m == "RCP"), eta=eta,
                        block=int(c.get("block", 1)), iters=int(c.get("iters", 15)))
        rp = RiskCalibratedPlanner(sc, em, cfg)
        res = rp.solve(x0)
        p = res["plan"]
        if m == "RCP0":       # risk of the nominal plan under its TV-LQR (for calibration)
            rp.cfg.z = 2.0
        cm = rp.predicted_risk(res)
        return dict(kind="rcp", X=p.X, s=p.s, U=p.U, L=rp.station_policy(res) if m == "RCP" else None,
                    info=dict(margin=p.margin, risk_margin=p.info.get("risk_margin"),
                              max_rudder_sd_deg=p.info.get("max_rudder_sd_deg"), cpu_nominal=res["cpu_nominal"],
                              history=[{k: v for k, v in h.items() if k != "rho"} for h in res["history"]]),
                    cpu_plan=res["cpu"],
                    pred=dict(p_contact=float(np.mean(cm <= 0)), q05=float(np.percentile(cm, 5)),
                              q10=float(np.percentile(cm, 10)), q50=float(np.percentile(cm, 50))))
    raise ValueError(m)


def get_plan(c, sc, x0, out_dir):
    m = c["method"]
    m_plan = "V1" if m in ("V1", "V1-LQI") else m          # same plan (and risk model) for V1 and V1-LQI
    eff = dict(unc=c.get("plan_unc") or c.get("unc"), sensor=c.get("plan_sensor_sd") or c.get("sensor_sd"),
               z=c.get("z"), block=c.get("block"))                      # what the planner actually uses
    key = hashlib.sha1((scene_key(c) + m_plan + json.dumps(eff, sort_keys=True, default=str)).encode()).hexdigest()[:16]
    path = Path(out_dir) / "plans" / f"{m_plan}_{key}.pkl"
    return cached_plan(path, lambda: compute_plan(c, sc, x0))


def cached_plan(path, compute, wait=3600.0):
    """Plan cache shared by parallel workers: the first worker takes a lock file and computes, the
    others wait for the result (or compute themselves after `wait` seconds, e.g. if the first died)."""
    path = Path(path)
    if path.exists():
        with open(path, "rb") as f:
            return pickle.load(f), True
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(".lock")
    try:
        fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
        owner = True
    except FileExistsError:
        owner = False
    if not owner:
        t0 = time.time()
        while time.time() - t0 < wait:
            if path.exists():
                time.sleep(0.5)
                with open(path, "rb") as f:
                    return pickle.load(f), True
            time.sleep(2.0)
    try:
        rec = compute()
        _atomic_pickle(rec, path)
    finally:
        if owner:
            try:
                os.remove(lock)
            except OSError:
                pass
    return rec, False


def controller_factory(c, sc, x0, rec):
    from bridgenav.planner import PassagePlanner, PlanResult
    from bridgenav.closedloop import PlanTracker, ILOSFollower
    from bridgenav.trackers import PolicyTracker
    from bridgenav.pathref import RefPath
    from bridgenav.rh import RecedingHorizon
    m = c["method"]
    ds = float(c.get("ds", 15.0))
    sensor_sd = float(c.get("sensor_sd", 0.07))
    if m == "ILOS":
        pl = PassagePlanner(sc, ds=ds)
        path = RefPath(pl.guess_path_xy(x0), ds=2.0)
        return lambda: ILOSFollower(sc.vessel, path)
    if m == "V1-RH":
        kw = dict(replan_every=float(c.get("replan_every_L", 1.5)) * sc.vessel.L, ds=ds)
        return lambda: RecedingHorizon(sc, horizon=math.inf, **kw)
    if rec is None or rec.get("X") is None:
        return None
    pl = PassagePlanner(sc, ds=ds)
    plan = PlanResult(ok=True, status=m, margin=float("nan"), s=rec["s"], X=rec["X"], U=rec["U"],
                      xy=np.array([pl.pos(rec["X"][k], rec["s"][k]) for k in range(len(rec["s"]))]),
                      solve_time=0.0, n_iter=0)
    hold = rec["kind"] == "rcp"
    if m == "V1":
        return lambda: PlanTracker(pl, plan)
    if m == "V1-STIFF":
        return lambda: PlanTracker(pl, plan, **STIFF)
    if m == "V1-LQI":
        from bridgenav.trackers import PlanTrackerI
        return lambda: PlanTrackerI(pl, plan)
    L = rec.get("L")
    if L is None:
        L = np.zeros((pl.N, 2 * (pl.N + 1)))
    return lambda: PolicyTracker(pl, plan, L, sensor_sd=sensor_sd, hold_rudder=hold)


def run_case(c):
    from run_spacing import build_case
    from bridgenav.experiment import run_closed_loop
    tr = c.get("truth")
    if tr:          # robustness cases: the truth differs from the planner's model in one factor
        c = dict(c, unc=dict(UNC0, **(tr.get("unc") or {})), sensor_sd=float(tr.get("sensor_sd", c.get("sensor_sd", 0.07))))
        if tr.get("plan_unc"):                       # ... or the planner is told the truth's statistics
            c["plan_unc"] = dict(UNC0, **tr["plan_unc"])
    out_dir = os.environ.get("RCP_OUT", "results/v2/rcp_bench")
    sc, x0, meta = build_case(c)
    rec = None
    cached = None
    if c["method"] not in ("ILOS", "V1-RH"):
        rec, cached = get_plan(c, sc, x0, out_dir)
    fac = controller_factory(c, sc, x0, rec)
    res = dict(meta={k: (float(v) if isinstance(v, (int, float, np.floating)) else v) for k, v in meta.items()},
               plan=None if rec is None else {k: v for k, v in rec.items() if k not in ("X", "s", "U", "L")},
               plan_cached=cached, runs=[])
    if fac is None:
        res["status"] = "no plan"
        return res
    unc = dict(UNC0, **(c.get("unc") or {}))
    unc.pop("kind", None)
    sim_sc = sc
    rg = (c.get("truth") or {}).get("rudder_gain")
    if rg is not None:             # model mismatch: the simulated ship's rudder differs from the planner's
        from dataclasses import replace as _replace
        from bridgenav.vessels import mismatched
        sim_sc = _replace(sc, vessel=mismatched(sc.vessel, rg))
    n_mc = int(c.get("n_mc", 25))
    base = int(c.get("seed_base", 0))
    sk = scene_key(c)
    if c.get("nominal_run", base == 0):
        r = run_closed_loop(sim_sc, fac(), noise=None)
        res["nominal"] = dict(clr=r["min_clearance"], contact=r["contact"], ground=r["grounding"],
                              max_rudder=r["max_rudder_deg"], time=r["time"])
    for k in range(base, base + n_mc):
        sd = zlib.crc32(f"{sk}|{k}".encode()) & 0x7FFFFFFF
        r = run_closed_loop(sim_sc, fac(), mc_seed=sd, unc=unc, noise=NOISE)
        res["runs"].append([k, round(r["min_clearance"], 3), int(r["contact"]), int(r["grounding"]),
                            round(r["max_rudder_deg"], 2), round(r["frac_rudder_gt20"], 4), round(r["time"], 1),
                            int(r["finished"])])
    res["run_fields"] = ["k", "clr", "contact", "grounding", "max_rudder", "frac_gt20", "time", "finished"]
    return res


def cost(c):
    m = c.get("method")
    w = {"V1-RH": 8.0, "RCP": 2.0, "POL": 1.5, "CCP": 1.3}.get(m, 1.0)
    return w * (2.5 if c.get("vessel") == "kvlcc2" else 1.0) * int(c.get("n_mc", 25)) / 25.0


if __name__ == "__main__":
    if "--out" in sys.argv:          # plan cache next to the results (inherited by the workers)
        os.environ["RCP_OUT"] = sys.argv[sys.argv.index("--out") + 1]
    runner.main(run_case, __doc__, cost=cost)
