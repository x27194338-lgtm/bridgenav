"""V2 experiment E - measured current errors in tight openings (real-current benchmark).

The St. Louis surveys (May 2016, Aug 2020, May 2024) mapped into the synthetic two-bridge geometry
(bridgenav.semireal): the navigator plans with the PRIOR survey, rescaled to the mean speed of the TRUE
survey (known discharge), and sails in the measured field of the true survey through openings of four
beams with a lateral offset of half a ship length. The prediction error is the real survey-to-survey
change of the flow pattern (not a sample of the planner's error model); only the sensor noise is random.
Planner error model: calibrated WITHOUT the true survey (results/v2/calib_current.json, "loo_model":
the two survey pairs that do not involve it), isotropic squared-exponential field at the resolved
(cross-channel) correlation length, its direction error, no speed-scale error (known discharge).
One configuration = (geometry variant, prior, truth, direction, lateral placement n0); per variant 6
ordered pairs x 2 directions x 4 placements = 48 configurations per navigator; the configuration is the
statistical unit (runs of one configuration share the current field and differ only in sensor noise).
Geometry variants (grid key `geom`): "real" D = 3L at the measured speeds (1.21-1.90 m/s, U_c/U =
0.43-0.68), "tight" D = 2L with both fields rescaled to 1.11 m/s (U_c/U = 0.4; the relative error
structure of the pair is unchanged). At the measured speeds a passage with D = 2L has no positive
nominal clearance downbound. Discharge (grid key `discharge`): "known" (purely real error: the
survey-to-survey change of the flow pattern) or "uncertain" (plus a 10 % speed-scale error per run).

Usage:
  python experiments/v2/run_rcp_semireal.py --config experiments/configs/v2/rcp_semireal.yaml --out results/v2/rcp_semireal --workers 32
"""
import json
import math
import os
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

from bridgenav import runner  # noqa: E402
import run_rcp_bench as rb  # noqa: E402

ZERO = dict(sd_scale=0.0, sd_dir_deg=0.0, sd_field=0.0, sd_field_n=None, ell=28.0, ell_n=None, K=8, spectrum="se")


def calib():
    p = ROOT / "results" / "v2" / "calib_current.json"
    if not p.exists():
        raise FileNotFoundError("results/v2/calib_current.json missing: run experiments/v2/calib_current_uncertainty.py "
                                "(step rcp_calib of scripts/run_v2.sh) first")
    return json.loads(p.read_text())


def discharge_sd(c):
    """Speed-scale (discharge) uncertainty of a configuration: "known" (the prior is rescaled to the true mean
    speed) or "uncertain" (in addition the true field is scaled by 1 + e_s, e_s ~ N(0, 0.10^2) drawn per run, as the
    10 % discharge uncertainty of the synthetic benchmark; the planner is told this uncertainty)."""
    return 0.10 if c.get("discharge", "known") == "uncertain" else 0.0


def rotation_calib():
    p = ROOT / "results" / "v2" / "calib_rotation.json"
    if not p.exists():
        raise FileNotFoundError("results/v2/calib_rotation.json missing: run experiments/v2/calib_rotation_scale.py "
                                "(step rcp_calib of scripts/run_v2_mid.sh) first")
    return json.loads(p.read_text())


def planner_unc(c, cal):
    """Error model of the planner for a configuration: leave-the-true-survey-out calibration.

    err_model "v2" (default): one global rotation of the flow (V2).
    err_model "mid": the direction error of calib_rotation.json (global + mid-scale part along the reach, maximum
    likelihood without the true survey). The cross-channel short-range field gives up the variance now carried by
    the mid-scale term (rel_n^2 - sd_mid^2), but not below the lane-level local part of the same fit."""
    if c.get("plan_unc"):
        return dict(c["plan_unc"])
    m = cal["loo_model"][str(c["truth"])]
    u = dict(rel=True, sd_scale=discharge_sd(c), sd_dir_deg=round(m["dir_deg"], 2), sd_field=round(m["rel_t"], 4),
             sd_field_n=round(m["rel_n"], 4), ell=round(m["ell_n"], 1), ell_n=round(m["ell_n"], 1), sd_min=0.02,
             spectrum="se", K=64)
    if c.get("err_model", "v2") == "mid":
        r = rotation_calib()["loo"][str(c["truth"])]["angle_deg"]["mid"]
        rel_n = math.sqrt(max(m["rel_n"] ** 2 - r["sd_m"] ** 2, r["sd_e"] ** 2))
        u.update(sd_dir_deg=round(math.degrees(r["sd_g"]), 2), sd_dir_mid_deg=round(math.degrees(r["sd_m"]), 2),
                 ell_dir=float(r["ell"]), sd_field_n=round(rel_n, 4))
    return u


def scenes(c, cal):
    from bridgenav.experiment import build_synthetic
    from bridgenav.semireal import build_semireal
    cfg = dict(c, Vc=0.0, direction=1, oblique_deg=0.0)
    geom, x0, meta = build_synthetic(cfg)
    plan_sc, truth_sc, info = build_semireal(geom, meta, ROOT, c["prior"], c["truth"], int(c["direction"]),
                                             float(c["n0"]), cal["mean_speed"], speed=c.get("speed"))
    meta.update(info)
    return plan_sc, truth_sc, x0, meta


def scene_key(c):
    keys = ("vessel", "D_L", "off_L", "width_B", "approach_L", "exit_L", "pier_lat", "pier_long", "ds",
            "prior", "truth", "direction", "n0", "speed", "discharge")
    return json.dumps({k: c.get(k) for k in keys}, sort_keys=True)


def with_geom(c):
    """Merge the geometry variant (grid key `geom`: name, D_L, optional speed) into the case, and an optional
    configuration dict (grid key `cfg`: prior, truth, direction, n0, discharge), used by pilots that list
    configurations instead of a full grid."""
    g = c.get("geom") or {}
    out = dict(c, **{k: v for k, v in g.items() if k != "name"})
    out.update(c.get("cfg") or {})
    return out


def run_case(c):
    from bridgenav.experiment import run_closed_loop
    c = with_geom(c)
    cal = calib()
    out_dir = os.environ.get("RCP_OUT", "results/v2/rcp_semireal")
    plan_sc, truth_sc, x0, meta = scenes(c, cal)
    Vc = float(meta["mean_speed"])                             # mean speed of the (rescaled) fields
    ua = rb.resolve_unc(planner_unc(c, cal), Vc)
    n_mc = int(c.get("n_mc", 10))
    base = int(c.get("seed_base", 0))
    sk = scene_key(c)
    res = dict(meta={k: (float(v) if isinstance(v, (int, float)) else v) for k, v in meta.items()}, unc_plan=ua,
               runs=[], run_fields=rb.RUN_FIELDS, n_expected=n_mc)
    rec, cached = None, None
    if c["method"] not in ("ILOS", "V1-RH", "RH-CE"):
        rec, cached = rb.get_plan(c, plan_sc, x0, out_dir, ua, sk=sk)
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
        r = run_closed_loop(truth_sc, fac(), mc_seed=sd, unc=dict(ZERO, sd_scale=discharge_sd(c)), noise=rb.NOISE)
        r["k"] = k
        res["runs"].append(rb.run_record(r))
    return res


def cost(c):
    return {"V1-RH": 25.0, "RH-CE": 25.0, "RCP": 3.0, "POL0": 2.0, "CCP": 1.5, "POL": 1.5, "HFB": 1.5}.get(c.get("method"), 1.0)


if __name__ == "__main__":
    if "--out" in sys.argv:
        os.environ["RCP_OUT"] = sys.argv[sys.argv.index("--out") + 1]
    runner.main(run_case, __doc__, cost=cost)
