"""Closed-loop comparison with Monte Carlo current uncertainty on synthetic two-bridge scenes.

One case = (scenario parameters, method). The plan (if any) is computed once with the nominal
current; then `n_mc` closed-loop runs are simulated with perturbed true currents (scale, direction,
smooth random field) and sensor noise. Seeds are derived from the scenario id, so every method
faces the same perturbations (paired comparison).
Methods: CL-ILOS, OURS, OURS-LOS, BLIND, OURS-RH, BLIND-RH, RH-<k>L (see experiment.controller_for).
The horizon study compares RH-<k>L with OURS-RH, which differ only in the look-ahead.
Usage:
  python experiments/run_closedloop.py --config experiments/configs/closedloop.yaml --out results/closedloop --workers 32
"""
import sys
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
from bridgenav.experiment import (build_synthetic, controller_for, run_closed_loop, plan_info,  # noqa: E402
                                  case_id, seed_of, is_rh, _clean)
from bridgenav import runner  # noqa: E402

SCEN_KEYS = ("vessel", "depth", "D_L", "off_L", "width_B", "Vc", "direction", "oblique_deg",
             "pier_lat", "pier_long", "approach_L", "exit_L", "skew_deg")


def run_case(c):
    sc, x0, meta = build_synthetic(c)
    scen = {k: c[k] for k in SCEN_KEYS if k in c}
    sid = case_id(scen)
    method = c["method"]
    n_mc = int(c.get("n_mc_rh", 10) if is_rh(method) else c.get("n_mc", 50))
    unc = c.get("uncertainty", dict(sd_scale=0.10, sd_dir_deg=3.0, sd_field=0.15, ell=300.0))
    noise = c.get("noise", dict(pos=0.5, psi=np.radians(0.2), r=np.radians(0.01)))
    rh_kw = c.get("rh_kw")
    ds = c.get("ds", 15.0)
    jit = bool(c.get("jit", False))
    cache = {}
    runs = []
    ctrl0 = controller_for(method, sc, x0, meta, cache, ds=ds, jit=jit, rh_kw=rh_kw)
    if ctrl0 is None:
        return _clean(dict(scenario_id=sid, meta=meta, plan=plan_info(method, cache, sc), runs=[], failed_plan=True))
    # nominal run (no perturbation, no noise); the full replanning log is kept for this run only
    nominal = run_closed_loop(sc, ctrl0)
    if hasattr(ctrl0, "log"):
        nominal["rh_log"] = ctrl0.log
    for k in range(n_mc):
        ctrl = controller_for(method, sc, x0, meta, cache, ds=ds, jit=jit, rh_kw=rh_kw)
        runs.append(run_closed_loop(sc, ctrl, mc_seed=seed_of(sid, k), unc=unc, noise=noise))
    return _clean(dict(scenario_id=sid, meta=meta, plan=plan_info(method, cache, sc), nominal=nominal, runs=runs))


METHOD_COST = {"OURS-RH": 10.0, "BLIND-RH": 10.0, "RH-8L": 8.0, "RH-4L": 5.0, "RH-2L": 3.0}


def cost(c):
    """Relative expected cost (replanning methods and KVLCC2 first)."""
    return METHOD_COST.get(c.get("method"), 1.0) * (2.5 if c.get("vessel") == "kvlcc2" else 1.0)


if __name__ == "__main__":
    runner.main(run_case, __doc__, cost=cost)
