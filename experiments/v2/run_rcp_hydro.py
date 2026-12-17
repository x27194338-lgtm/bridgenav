"""H1 - navigation in shallow-water flows (bridgenav.hydro): plan on the forecast solution, sail in a member's.

One case = (scenario, ensemble member, navigator, chunk of seeds). The planner's error model is the
leave-one-member-out calibration of hydro_fields.py (<fields>/calib_<scenario>.json; err_model "mid": global +
mid-scale direction error, "v2": one global rotation). The truth is the member's time-averaged flow (or its last
snapshot with snapshot: true); random are only the sensor noise, since the discharge, roughness and inflow errors
are inside the member's flow. Geometry: experiment.build_synthetic with the banks of the flow domain
(river_half_L) and no analytic current; the plan scene sails the forecast solution, the truth scene the member's.
The members are the statistical units (runs of one member share its flow and differ only in sensor noise).

Usage:
  python experiments/v2/run_rcp_hydro.py --config experiments/configs/v2/rcp_hydro.yaml --out results/v2/rcp_hydro \
      --fields results/v2/hydro_fields --workers 32
"""
import json
import os
import sys
import zlib
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

from bridgenav import runner  # noqa: E402
import run_rcp_bench as rb  # noqa: E402

ZERO = dict(sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.0, sd_field_n=None, ell=28.0, ell_n=None, K=8, spectrum="se")


def fields_dir():
    return Path(os.environ.get("HYDRO_FIELDS", "results/v2/hydro_fields"))


def with_nav(c):
    """Merge the navigator dict (grid key `nav`: method, err_model) into the case."""
    return dict(c, **(c.get("nav") or {}))


SCENE_KEYS = ("vessel", "D_L", "off_L", "width_B", "approach_L", "exit_L", "pier_lat", "pier_long", "ds", "river_half_L",
              "scenario")


def scene_key(c):
    """Key of the run seeds: the scene, the member and the truth variant."""
    return json.dumps({k: c.get(k) for k in SCENE_KEYS + ("member", "snapshot")}, sort_keys=True)


def plan_key(c):
    """Key of the plan cache: the forecast scene only (one V1 plan per scenario; error-model-dependent designs
    are keyed by their model as well, so every member still gets its own leave-one-out design)."""
    return json.dumps({k: c.get(k) for k in SCENE_KEYS}, sort_keys=True)


def planner_unc(c):
    cal = json.loads((fields_dir() / f"calib_{c['scenario']}.json").read_text())
    return dict(cal["loo"][c["member"]][c.get("err_model", "mid")]), float(cal["mean_speed"])


def scenes(c):
    from bridgenav.experiment import build_synthetic
    from bridgenav.hydro import load_field, field_current
    from bridgenav.hydro import reach_from_cfg
    geom, x0, meta = build_synthetic(dict(c, Vc=0.0, direction=1, oblique_deg=0.0))
    fd = fields_dir() / "fields"
    pred = load_field(fd / f"{c['scenario']}_pred.npz")
    tru = load_field(fd / f"{c['scenario']}_{c['member']}.npz")
    mine = reach_from_cfg(c, L=meta["L"], B=meta["B"])
    for f in (pred, tru):                          # the navigation scene must be the flow's geometry
        r = f["meta"]["reach"]
        for k in ("L", "B", "D_L", "off_L", "width_B", "approach_L", "exit_L", "pier_lat", "pier_long", "bank_lo", "bank_hi"):
            if abs(float(r[k]) - float(getattr(mine, k))) > 1e-6:
                raise ValueError(f"flow field {f['meta'].get('member')} has {k} = {r[k]}, the scene {getattr(mine, k)}")
    meta.update(scenario=c["scenario"], member=c["member"], Q_pred=pred["meta"]["Q"], Q_truth=tru["meta"]["Q"],
                skew_truth=tru["meta"]["skew"], manning_truth=tru["meta"]["manning"])
    return (replace(geom, current=field_current(pred)),
            replace(geom, current=field_current(tru, snapshot=bool(c.get("snapshot", False)))), x0, meta)


def run_case(c):
    from bridgenav.experiment import run_closed_loop
    c = with_nav(c)
    out_dir = os.environ.get("RCP_OUT", "results/v2/rcp_hydro")
    plan_sc, truth_sc, x0, meta = scenes(c)
    u, Vc = planner_unc(c)
    ua = rb.resolve_unc(u, Vc)
    rh = c["method"] in ("RH-CE", "V1-RH")
    n_mc = int(c.get("n_mc_rh", c.get("n_mc", 10)) if rh else c.get("n_mc", 10))
    base = int(c.get("seed_base", 0))
    sk = scene_key(c)
    res = dict(meta={k: (float(v) if isinstance(v, (int, float)) else v) for k, v in meta.items()}, unc_plan=ua,
               mean_speed=Vc, runs=[], run_fields=rb.RUN_FIELDS, n_expected=n_mc)
    rec, cached = None, None
    if c["method"] not in ("ILOS", "V1-RH", "RH-CE"):
        rec, cached = rb.get_plan(c, plan_sc, x0, out_dir, ua, sk=plan_key(c))
    res["plan"] = None if rec is None else {k: v for k, v in rec.items() if k not in rb.BIG_KEYS}
    res["plan_cached"] = cached
    fac = rb.controller_factory(c, plan_sc, x0, rec, ua)
    if fac is None:
        res["status"] = "no plan"
        return res
    if base == 0:
        r = run_closed_loop(truth_sc, fac(), noise=None)
        res["nominal"] = dict(clr=r["min_clearance"], failure=r["failure"], clr_bridge=r["clr_bridge"],
                              max_rudder=r["max_rudder_deg"], time=r["time"])
    for k in range(base, base + n_mc):
        sd = zlib.crc32(f"{sk}|{k}".encode()) & 0x7FFFFFFF
        r = run_closed_loop(truth_sc, fac(), mc_seed=sd, unc=ZERO, noise=rb.NOISE)
        r["k"] = k
        res["runs"].append(rb.run_record(r))
    return res


def cost(c):
    m = with_nav(c)["method"]
    return {"RH-CE": 12.0, "RCP": 3.0, "FUS-RCP": 3.0, "HIST-RCP": 2.5, "CC-LQG": 1.5, "POL": 1.5, "HFB": 1.5}.get(m, 1.0)


if __name__ == "__main__":
    if "--out" in sys.argv:
        os.environ["RCP_OUT"] = sys.argv[sys.argv.index("--out") + 1]
    if "--fields" in sys.argv:
        i = sys.argv.index("--fields")
        os.environ["HYDRO_FIELDS"] = sys.argv[i + 1]
        del sys.argv[i:i + 2]
    runner.main(run_case, __doc__, cost=cost)
