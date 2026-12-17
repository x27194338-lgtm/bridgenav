"""V2 experiment C - St. Louis harbour (four bridges, measured currents): risk-calibrated passage
planning (RCP) vs baselines in a real geometry.

Real geometry (USACE IENC U37UM155: MLK, Eads, Poplar Street, MacArthur; official sailing line) and the
three USGS depth-averaged ADCP surveys (May 2016, Aug 2020, May 2024). The surveys cover only s ~ 1940-
2440 m of the downbound sailing line (Poplar Street bridge, approach to MacArthur); elsewhere the field is
the nearest measured cross-section held constant along the channel (bridgenav.site_stlouis). Every run
therefore records the minimum clearance per bridge, so that the measured bridges (Poplar Street,
MacArthur) can be evaluated separately from the extrapolated ones (MLK, Eads). GMS inland motor vessel.

Two kinds of truth (case key `prior`):
  prior == survey  the navigator knows the field of the day; statistical error drawn from the calibrated
                   model (isotropic at the curved sailing line, amplitudes relative to the survey's mean
                   speed; paired Monte Carlo seeds);
  prior != survey  the navigator plans with ANOTHER survey, rescaled to the mean speed of the true one
                   (known discharge), and sails in the true survey's field: the mismatch is the real
                   survey-to-survey change of the flow pattern; only sensor noise is random. The planner's
                   error model is then calibrated without the true survey (calib_current.json loo_model).
Navigators: ILOS on the official sailing line, and the plan-based navigators of run_rcp_bench (V1, LQG,
POL share one v1 plan; RCP0, CCP, RCP share one nominal SCP plan; block policies of `block` stations).

Usage:
  python experiments/v2/run_rcp_site.py --config experiments/configs/v2/rcp_site.yaml --out results/v2/rcp_site --workers 32
"""
import json
import os
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

import bridgenav.site_stlouis as site_stlouis  # noqa: E402
from bridgenav import runner  # noqa: E402
import run_rcp_bench as rb  # noqa: E402

site_stlouis.SURVEYS.setdefault("2016", "data/usgs_stl_2016")
# mean along-channel speed of each survey in the reach covered by all three (m/s), from
# experiments/v2/calib_current_uncertainty.py (results/v2/calib_current.json)
MEAN_SPEED = {"2016": 1.5454, "2020": 1.2084, "2024": 1.9010}
ZERO = dict(sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.0, sd_field_n=None, ell=28.0, ell_n=None, K=8, spectrum="se")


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


def scene_key(c):
    keys = ("survey", "prior", "scale", "direction", "ds")
    return json.dumps({k: c.get(k) for k in keys}, sort_keys=True, default=str)


def swap(c):
    return str(c.get("prior") or c["survey"]) != str(c["survey"])


def uncertainties(c):
    """(truth parameters, planner parameters) resolved at the survey's mean speed."""
    Vc = MEAN_SPEED[str(c["survey"])] * float(c.get("scale", 1.0))
    if swap(c):
        if c.get("plan_unc"):
            pu = dict(c["plan_unc"])
        else:
            cal = json.loads((ROOT / "results" / "v2" / "calib_current.json").read_text())
            m = cal["loo_model"][str(c["survey"])]
            pu = dict(rel=True, sd_scale=0.0, sd_dir_deg=round(m["dir_deg"], 2), sd_field=round(m["rel_t"], 4),
                      sd_field_n=round(m["rel_n"], 4), ell=round(m["ell_n"], 1), ell_n=round(m["ell_n"], 1),
                      sd_min=0.02, spectrum="se", K=64)
        return ZERO, rb.resolve_unc(dict(pu, iso=True), Vc)
    u = dict(c.get("unc") or {}, iso=True)
    pu = dict(c.get("plan_unc") or u, iso=True)
    return rb.resolve_unc(u, Vc), rb.resolve_unc(pu, Vc)


def run_case(c):
    from bridgenav.closedloop import ILOSFollower
    from bridgenav.experiment import run_closed_loop
    out_dir = Path(os.environ.get("RCP_OUT", "results/v2/rcp_site"))
    truth, plan_sc, x0, meta = scenes(c)
    ua_truth, ua_plan = uncertainties(c)
    m = c["method"]
    sk = scene_key(c)
    n_mc = int(c.get("n_mc", 20))
    base = int(c.get("seed_base", 0))
    res = dict(meta={k: v for k, v in meta.items() if k != "openings"}, openings=meta.get("openings"),
               unc_truth=ua_truth, unc_plan=ua_plan, runs=[], run_fields=rb.RUN_FIELDS, n_expected=n_mc)
    rec, cached = None, None
    if m == "ILOS":
        fac = lambda: ILOSFollower(truth.vessel, truth.path)          # noqa: E731
    else:
        rec, cached = rb.get_plan(c, plan_sc, x0, out_dir, ua_plan, sk=sk)
        fac = rb.controller_factory(c, plan_sc, x0, rec, ua_plan)
    res["plan"] = None if rec is None else {k: v for k, v in rec.items() if k not in rb.BIG_KEYS}
    res["plan_cached"] = cached
    if fac is None:
        res["status"] = "no plan"
        return res
    if base == 0:
        r = run_closed_loop(truth, fac(), noise=None)
        res["nominal"] = dict(clr=r["min_clearance"], failure=r["failure"], bank=r["min_bank_clearance"],
                              max_rudder=r["max_rudder_deg"], time=r["time"], clr_bridge=r["clr_bridge"])
    for k in range(base, base + n_mc):
        seed = zlib.crc32(f"{sk}|{k}".encode()) & 0x7FFFFFFF
        r = run_closed_loop(truth, fac(), mc_seed=seed, unc=ua_truth, noise=rb.NOISE)
        r["k"] = k
        res["runs"].append(rb.run_record(r))
    return res


def cost(c):
    return {"RCP": 6.0, "CCP": 3.0, "POL": 3.0, "RCP0": 2.0, "V1": 2.0, "LQG": 2.0}.get(c.get("method"), 1.0) * int(c.get("n_mc", 20)) / 20.0


if __name__ == "__main__":
    if "--out" in sys.argv:
        os.environ["RCP_OUT"] = sys.argv[sys.argv.index("--out") + 1]
    runner.main(run_case, __doc__, cost=cost)
