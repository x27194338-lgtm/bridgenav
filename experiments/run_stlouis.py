"""St. Louis harbour real case (IENC geometry + USGS ADCP currents), closed loop with Monte Carlo.

One case = (survey, current scale, direction, method). Methods: SAIL-ILOS (follow the official
IENC sailing line with integral LOS), OURS, BLIND, OURS-RH, RH-<k>L (see experiment.controller_for).
Per case: plan record with its certificate (plan-based methods), the outer bound of the passage
(method OURS only; it does not depend on the method), a nominal closed-loop run and n_mc perturbed
runs (paired seeds across methods).
Usage:
  python experiments/run_stlouis.py --config experiments/configs/stlouis.yaml --out results/stlouis --workers 16
Requires data: python scripts/download_data.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
from bridgenav.site_stlouis import build_stlouis  # noqa: E402
from bridgenav.vessels import gms, kvlcc2  # noqa: E402
from bridgenav.experiment import (controller_for, run_closed_loop, plan_info, case_id, seed_of,  # noqa: E402
                                  is_rh, envelope_for, bound_case, classify, _clean)
from bridgenav.closedloop import ILOSFollower  # noqa: E402
from bridgenav import runner  # noqa: E402


def run_case(c):
    v = gms(depth=c.get("depth", 10.0)) if c.get("vessel", "gms") == "gms" else kvlcc2(L=c.get("L", 200.0))
    sc, x0, meta, site = build_stlouis(ROOT, v, direction=int(c["direction"]), survey=str(c["survey"]),
                                       scale=float(c["scale"]), depth=c.get("depth", 10.0))
    scen = {k: c[k] for k in ("vessel", "survey", "scale", "direction", "depth") if k in c}
    sid = case_id(scen)
    method = c["method"]
    n_mc = int(c.get("n_mc_rh", 10) if is_rh(method) else c.get("n_mc", 50))
    unc = c.get("uncertainty", dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15, ell=300.0))
    noise = c.get("noise", dict(pos=0.5, psi=np.radians(0.2), r=np.radians(0.01)))
    ds = c.get("ds", 15.0)
    jit = bool(c.get("jit", False))
    rh_kw = c.get("rh_kw")
    cache = {}

    def make():
        if method == "SAIL-ILOS":
            return ILOSFollower(sc.vessel, sc.path)
        return controller_for(method, sc, x0, meta, cache, ds=ds, jit=jit, rh_kw=rh_kw)

    ctrl0 = make()
    out = dict(scenario_id=sid, meta=meta)
    env = None
    if method == "OURS" and c.get("outer_bound", True):
        env = envelope_for(sc.vessel, c.get("delta_plan_deg", 20.0), sc=sc)
        ob = bound_case(sc, x0, env, **(c.get("bound_kw") or {}))
        out["outer"] = ob
    out["plan"] = plan_info(method, cache, sc, env=env)
    if method == "OURS":
        certs = [out["plan"].get("cert") or {}, out["plan"].get("cert1") or {}]
        m_hi = (out.get("outer") or {}).get("m_hi")
        lows = [cc["m_lo"] for cc in certs if cc.get("m_lo") is not None]
        m_lo = max(lows) if lows else None
        out["plan"]["m_lo"] = m_lo
        out["plan"]["status"] = classify(m_lo is not None and m_lo > 0, bool(out["plan"].get("nlp_ok")), m_hi)
        out["gap"] = (m_hi - m_lo) if (m_hi is not None and m_lo is not None) else None
        out["bound_violation"] = bool(m_hi is not None and m_lo is not None and m_lo > m_hi + 1e-6)
        out["envelope_violation"] = any(cc.get("envelope_ok") is False for cc in certs)
    if ctrl0 is None:
        out.update(runs=[], failed_plan=True)
        return _clean(out)
    out["nominal"] = run_closed_loop(sc, ctrl0)
    if hasattr(ctrl0, "log"):
        out["nominal"]["rh_log"] = ctrl0.log
    runs = []
    for k in range(n_mc):
        ctrl = make()
        runs.append(run_closed_loop(sc, ctrl, mc_seed=seed_of(sid, k), unc=unc, noise=noise))
    out["runs"] = runs
    return _clean(out)


METHOD_COST = {"OURS-RH": 20.0, "BLIND-RH": 20.0, "RH-8L": 10.0, "RH-4L": 5.0, "OURS": 2.0, "BLIND": 1.5}


def cost(c):
    """Relative expected cost (replanning methods, upbound and strong currents first)."""
    return (METHOD_COST.get(c.get("method"), 1.0) * (1.3 if int(c.get("direction", 1)) < 0 else 1.0)
            * (0.5 + float(c.get("scale", 1.0))))


if __name__ == "__main__":
    runner.main(run_case, __doc__, cost=cost)
