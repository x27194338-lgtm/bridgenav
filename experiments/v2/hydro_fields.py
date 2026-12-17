"""H0: shallow-water flow ensembles of the two-bridge reach and the planner's error models (bridgenav.hydro).

For each scenario (flow direction, forecast cross-section mean speed as a fraction of the ship's speed) the
forecast solution (forecast discharge, roughness, symmetric inflow) and `n` ensemble members drawn from the
forecast uncertainty: discharge factor ~ N(1, sd_Q), inflow skew ~ N(0, sd_skew) (share of the discharge shifted
across the channel), Manning n ~ U(lo, hi). Fields: <out>/fields/<scenario>_<member>.npz ("pred" = forecast).
Then every member gets the planner's error model calibrated on the OTHER members of its scenario (leave one
out): <out>/calib_<scenario>.json, with the "mid" (global + mid-scale direction error) and "v2" (one global
rotation) models and the residual statistics. Resumable: existing fields are kept.

Usage:
  python experiments/v2/hydro_fields.py --config experiments/configs/v2/hydro_fields.yaml --out results/v2/hydro_fields \
      --workers 16 [--smoke] [--calib-only]
"""
import argparse
import json
import multiprocessing as mp
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from bridgenav import hydro  # noqa: E402

SMOKE_SOLVER = dict(t_spin=60.0, t_avg=30.0, yieldstep=10.0, area_max=400.0, area_fine=60.0, grid_h=10.0)


def smoke_config(cfg):
    """The smoke variant of a configuration: tiny mesh, short spin-up, 3 members, the first scenario."""
    return dict(cfg, solver=dict(SMOKE_SOLVER), ensemble=dict(cfg["ensemble"], n=3), scenarios=cfg["scenarios"][:1])


def members(cfg, scenario):
    """[(member name, parameters)] of one scenario: the forecast and n draws. Every scenario draws its own
    members (seed = (ensemble seed, crc32 of the scenario name)), so members of different scenarios are
    independent units of the statistical tests."""
    e, f = cfg["ensemble"], cfg["forecast"]
    rng = np.random.default_rng([int(e.get("seed", 2027)), zlib.crc32(str(scenario).encode())])
    out = [("pred", dict(q_factor=1.0, skew=float(f.get("skew", 0.0)), manning=float(f["manning"]), bed=None))]
    bed = e.get("bed")
    for i in range(int(e["n"])):
        par = dict(q_factor=float(1.0 + e["sd_Q"] * rng.standard_normal()),
                   skew=float(e["sd_skew"] * rng.standard_normal()),
                   manning=float(rng.uniform(*e["manning"])))
        par["bed"] = dict(bed, seed=int(rng.integers(0, 2 ** 31 - 1))) if bed else None
        out.append((f"m{i:02d}", par))
    return out


def job(args):
    cfg, sc, name, par, path = args
    t0 = time.time()
    try:
        reach = hydro.reach_from_cfg(cfg["reach"])
        Q = hydro.discharge_for(reach, float(sc["Uc_U"]) * float(cfg["ship_speed"])) * par["q_factor"]
        res = hydro.run_flow(reach, Q, manning=par["manning"], skew=par["skew"], direction=int(sc["direction"]),
                             bed=par["bed"], name=f"{sc['name']}_{name}", **cfg["solver"])
        res["meta"].update(scenario=sc["name"], member=name, q_factor=par["q_factor"])
        hydro.save_field(path, res)
        return name, sc["name"], True, time.time() - t0, res["meta"]["n_triangles"]
    except Exception as e:  # noqa: BLE001
        return name, sc["name"], False, time.time() - t0, repr(e)


def missing_fields(cfg, out):
    """Expected flow fields that are absent or unreadable."""
    bad = []
    for sc in cfg["scenarios"]:
        for name, _ in members(cfg, sc["name"]):
            path = Path(out) / "fields" / f"{sc['name']}_{name}.npz"
            try:
                hydro.load_field(path)
            except Exception:  # noqa: BLE001  (missing or truncated)
                bad.append(f"{sc['name']}_{name}")
    return bad


def completeness(cfg, out):
    """(missing fields, scenarios whose calibration is missing or lacks a member): both empty when complete."""
    bad_cal = []
    for sc in cfg["scenarios"]:
        ms = [m for m, _ in members(cfg, sc["name"]) if m != "pred"]
        p = Path(out) / f"calib_{sc['name']}.json"
        try:
            loo = json.loads(p.read_text())["loo"]
            if any(m not in loo or "mid" not in loo[m] or "v2" not in loo[m] for m in ms):
                bad_cal.append(sc["name"])
        except Exception:  # noqa: BLE001
            bad_cal.append(sc["name"])
    return missing_fields(cfg, out), bad_cal


def calibrate(cfg, out):
    """Leave-one-member-out planner models of every scenario; requires the complete ensemble."""
    bad = missing_fields(cfg, out)
    if bad:
        raise RuntimeError(f"calibration needs every flow field; missing or unreadable: {bad}")
    reach = hydro.reach_from_cfg(cfg["reach"])
    for sc in cfg["scenarios"]:
        fdir = out / "fields"
        pred = hydro.load_field(fdir / f"{sc['name']}_pred.npz")
        ms = [m for m, _ in members(cfg, sc["name"]) if m != "pred"]
        stats = {m: hydro.residual_stats(reach, pred, hydro.load_field(fdir / f"{sc['name']}_{m}.npz")) for m in ms}
        allm = hydro.planner_models(list(stats.values()))
        loo = {m: {k: v for k, v in hydro.planner_models([stats[q] for q in ms if q != m]).items() if k in ("mid", "v2", "lr")}
               for m in ms}
        vc = float(np.mean([s["Vc"] for s in stats.values()]))
        allm["diag"]["floor_deg"] = float(np.degrees(0.02 / vc))      # run_rcp_bench floor sd_min = 0.02 m/s
        par = dict(members(cfg, sc["name"]))
        rec = dict(scenario=sc, mean_speed=vc, parameters=par,
                   pooled={k: v for k, v in allm.items() if k in ("mid", "v2", "lr", "diag")},
                   fit_mid={k: v for k, v in allm["fit_mid"].items() if k != "profile"},
                   fit_v2={k: v for k, v in allm["fit_v2"].items() if k != "profile"},
                   members={m: dict(a=stats[m]["a"], rel_t=stats[m]["rel_t"], rel_n=stats[m]["rel_n"],
                                    rel_n_all=stats[m]["rel_n_all"], dir_deg_mean=float(np.degrees(np.nanmean(stats[m]["A"]))),
                                    dir_deg_sd=float(np.degrees(np.nanstd(stats[m]["A"])))) for m in ms},
                   loo=loo)
        tmp = out / f"calib_{sc['name']}.json.tmp"
        tmp.write_text(json.dumps(rec, indent=1))
        tmp.replace(out / f"calib_{sc['name']}.json")
        fm = allm["fit_mid"]
        d = allm["diag"]
        print(f"{sc['name']}: {len(ms)} members; scale sd {allm['mid']['sd_scale']:.3f}; direction global "
              f"{np.degrees(fm['sd_g']):.2f} deg, mid-scale {np.degrees(fm['sd_m']):.2f} deg at {fm['ell']:.0f} m "
              f"({d['ell_dir_over_local']:.1f} x the local cross length), local {np.degrees(fm['sd_e']):.2f} deg "
              f"(LR {allm['lr']:.1f}); planner floor {d['floor_deg']:.2f} deg; field along {allm['mid']['sd_field']:.3f} "
              f"({allm['mid']['ell']:.0f}/{allm['mid']['ell_n']:.0f} m), cross {allm['mid']['sd_field_n']:.3f} "
              f"({allm['mid']['ell_cross']:.0f}/{allm['mid']['ell_cross_n']:.0f} m)")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="experiments/configs/v2/hydro_fields.yaml")
    ap.add_argument("--out", default="results/v2/hydro_fields")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--smoke", action="store_true", help="tiny mesh, short spin-up, 3 members, first scenario")
    ap.add_argument("--calib-only", action="store_true")
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    if a.smoke:
        cfg = smoke_config(cfg)
    out = Path(a.out)
    (out / "fields").mkdir(parents=True, exist_ok=True)
    (out / "config_used.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    if not a.calib_only:
        todo = []
        for sc in cfg["scenarios"]:
            for name, par in members(cfg, sc["name"]):
                path = out / "fields" / f"{sc['name']}_{name}.npz"
                if not path.exists():
                    todo.append((cfg, sc, name, par, str(path)))
        print(f"{len(todo)} flow solutions to compute with {a.workers} workers", flush=True)
        t0 = time.time()
        failed = []
        if todo:
            with mp.get_context("spawn").Pool(a.workers, maxtasksperchild=1) as pool:
                for i, (name, scn, ok, wall, info) in enumerate(pool.imap_unordered(job, todo)):
                    print(f"[{i + 1}/{len(todo)}] {scn} {name} ok={ok} {wall:.0f}s {info}  (elapsed {time.time() - t0:.0f}s)",
                          flush=True)
                    if not ok:
                        failed.append(f"{scn}_{name}: {info}")
        if failed:
            print(f"FLOW FIELDS INCOMPLETE: {len(failed)} solutions failed (re-run to retry):", *failed, sep="\n  ")
            sys.exit(1)
    calibrate(cfg, out)
    bad_fields, bad_cal = completeness(cfg, out)
    if bad_fields or bad_cal:
        print(f"FLOW FIELDS INCOMPLETE: fields {bad_fields}, calibration {bad_cal}")
        sys.exit(1)
    print("FLOW FIELDS COMPLETE")


if __name__ == "__main__":
    main()
