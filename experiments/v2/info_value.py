"""Value of information and its quality for passage policies (analytic, linear closed-loop model).

For a few benchmark scenes, the plans of V2 (V1's max-min plan; RCP's joint plan) are recomputed with the
production settings of run_rcp_bench.get_plan (cached in --out/plans). On each plan, policies that use
different information are designed and evaluated with the closed-form model (bridgenav.infoset):

  info set   measurements                                            design model of the log
  none       tracker only (V1 / RCP0-style)                          -
  cur        measured current (GNSS - log), station means            unbiased (as V2: LQG, POL, RCP)
  cur_b      measured current                                         scale sd 2 %, misalignment sd 1 deg
  hist       purified history (n, psi, v, r), HFB model-error floor   unbiased (as V2: HFB) / biased prior
  fus        measured current + purified history                      scale sd 2 %, misalignment sd 1 deg

Every policy is evaluated against the TRUE measurement map (with the log-bias loading) for the nominal log
and for the V2 robustness truth (scale +2 %, misalignment +1 deg): risk-calibrated margin, contact
probability and 5 % quantile of the passage's minimum clearance (linear-Gaussian Monte Carlo), and the
prescient bound of each information set (the margin no linear feedback on those measurements can exceed).
The V2 policies (LQG, POL, HFB on the V1 plan; RCP's own policy) are evaluated as designed, so the analytic
predictions can be checked against the V2 robustness simulations (rcp_robust, log_bias truth).

  python experiments/v2/info_value.py --out results/v2_local/info --workers 3
  python experiments/v2/info_value.py --out results/v2/rcp_info_analytic --set bench --light --workers 8   (server)
Scenes: "D:U" (GMS, W = 4B) or "vessel:D:U[:W]"; --set bench = the 24 benchmark scenes, --set envelope = the
operating-envelope scenes (GMS, D = 3L: following currents 0.4-0.95 at W = 4B and widths 3-5B at 0.8).
--light (server): only the designs the paper uses (V2 policies; on RCP's plan cur_b, hist_b, fus_b).
"""
import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).absolute().parent))

FIXED = dict(approach_L=6.0, exit_L=4.0, pier_lat=12.0, pier_long=25.0, ds=15.0, off_L=0.5, n_mc=25,
             sensor_sd=0.07, z=2.0, block=2)
SCENES = [("gms", 3.0, -0.3, 4.0), ("gms", 3.0, 0.4, 4.0), ("gms", 3.0, 0.8, 4.0), ("gms", 2.0, 0.4, 4.0),
          ("gms", 4.0, 0.8, 4.0)]
BENCH = [(v, d, u, 4.0) for v in ("gms", "kvlcc2") for d in (2.0, 3.0, 4.0) for u in (-0.3, 0.0, 0.4, 0.8)]
ENVELOPE = ([("gms", 3.0, u, 4.0) for u in (0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95)]
            + [("gms", 3.0, 0.8, w) for w in (3.0, 3.5, 4.5, 5.0)])
BIAS_TRUE = (0.02, math.radians(1.0))
PRIOR = dict(sd_b=0.02, sd_eps_deg=1.0)


def scene_case(D_L, Uc_U, method, vessel="gms", width_B=4.0):
    return dict(FIXED, D_L=D_L, Uc_U=Uc_U, method=method, vessel=vessel, width_B=width_B)


def scene_name(vessel, D_L, Uc_U, width_B=4.0):
    return f"{vessel}_D{D_L:g}_U{Uc_U:+.2f}_W{width_B:g}"


def parse_scenes(spec):
    """'3:0.8' (GMS, W = 4B) or 'kvlcc2:2:0.4[:4.5]', comma-separated; or a named set (bench, envelope)."""
    if spec in (None, ""):
        return list(SCENES)
    if spec == "bench":
        return list(BENCH)
    if spec == "envelope":
        return list(ENVELOPE)
    out = []
    for item in spec.split(","):
        f = item.split(":")
        if f[0] in ("gms", "kvlcc2"):
            out.append((f[0], float(f[1]), float(f[2]), float(f[3]) if len(f) > 3 else 4.0))
        else:
            out.append(("gms", float(f[0]), float(f[1]), float(f[2]) if len(f) > 2 else 4.0))
    return out


def analyse_scene(args):
    vessel, D_L, Uc_U, width_B, out, light = args
    import run_rcp_bench as rb
    from run_spacing import build_case
    from bridgenav import stochlin as sl
    from bridgenav import infoset as ins
    from bridgenav.policyopt import optimize_policy_h2
    t_start = time.time()
    c = scene_case(D_L, Uc_U, "V1", vessel=vessel, width_B=width_B)
    sc, x0, meta = build_case(c)
    Vc = abs(float(meta["Uc"]))
    _, u_plan = rb.merged_unc(c)
    ua = rb.resolve_unc(u_plan, Vc)
    em = rb.error_model(ua)
    eta = rb.eta_of(c)
    recs = {}
    for m in ("V1", "LQG", "POL", "HFB", "RCP0", "RCP"):
        rec, _ = rb.get_plan(dict(c, method=m), sc, x0, out, ua)
        recs[m] = rec
    res = dict(scene=dict(vessel=vessel, D_L=D_L, Uc_U=Uc_U, width_B=width_B), meta={k: float(v) for k, v in meta.items() if isinstance(v, (int, float))},
               plans={}, cpu_plans={m: recs[m].get("cpu_plan") for m in recs})
    hfb_floor = rb.HFB_FLOOR * np.array(rb.HFB_FLOOR_SD)
    for plan_name, base in (("V1", recs["V1"]), ("RCP", recs["RCP"])):
        if base.get("X") is None:
            res["plans"][plan_name] = dict(error="no plan")
            continue
        pl, plan = rb.plan_objects(base, sc, float(c["ds"]))
        lm = sl.linearize(pl, plan)
        cs = sl.clearance_sensitivities(pl, plan)
        K, _ = sl.tracker_gains(pl, plan, lm)
        T0, U0, Sn, Su = ins.augmented_maps(lm, plan, K, rb.NOISE)
        C = em.cov(lm.P, lm.Vnom, S=lm.s, Nn=plan.X[:, 0], theta=lm.theta)
        nw = C.shape[0]
        Ca0 = ins.augmented_cov(C)                    # model without log bias (as V2)
        Cab = ins.augmented_cov(C, **PRIOR)           # model with an uncalibrated log
        delta0 = plan.X[:-1, 5]
        cur = ins.current_rows(plan, nw, eta)
        hist = ins.history_rows(plan, T0, Sn, rb.NOISE, floor=hfb_floor)
        fus = ins.stack(cur, hist)
        pols = {}
        t0 = time.time()
        if plan_name == "V1":
            pols["none (V1)"] = (None, cur)
            pols["cur, H2 (LQG)"] = (recs["LQG"]["L"], cur)
            pols["cur (POL)"] = (recs["POL"].get("L"), cur)
            pols["hist (HFB)"] = (recs["HFB"].get("L"), hist)
        else:
            pols["none (tracker on RCP plan)"] = (None, cur)
            pols["cur (RCP joint)"] = (recs["RCP"]["L"], cur)
            if not light:
                r = ins.design(lm, K, cs, Ca0, T0, Sn, Su, delta0, cur)
                pols["cur (frozen plan)"] = (r.get("L"), cur)
            h2 = optimize_policy_h2(lm, K, C, T0[:, :, :nw], eta=eta)
            pols["cur, H2"] = (np.hstack([h2["L"]]), cur)
        new = (("cur_b", cur, Cab), ("hist_b", hist, Cab), ("fus_b", fus, Cab), ("fus (no bias model)", fus, Ca0))
        if light:            # server: the designs the paper uses, on RCP's plan only
            new = new[:3] if plan_name == "RCP" else ()
        for name, meas, Ca in new:
            r = ins.design(lm, K, cs, Ca, T0, Sn, Su, delta0, meas)
            pols[name] = (r.get("L") if r.get("ok") else None, meas) if r.get("ok") else (None, meas)
            if not r.get("ok"):
                pols[name] = ("failed", r.get("status"))
        t_design = time.time() - t0
        rows = {}
        for name, (L, meas) in pols.items():
            if isinstance(L, str):
                rows[name] = dict(error=meas)
                continue
            if L is not None and L.shape[1] != meas[0].shape[0]:
                rows[name] = dict(error=f"shape {L.shape} vs {meas[0].shape}")
                continue
            e0 = ins.evaluate(lm, K, cs, T0, Sn, C, L, meas, bias_true=(0.0, 0.0))
            e1 = ins.evaluate(lm, K, cs, T0, Sn, C, L, meas, bias_true=BIAS_TRUE)
            rows[name] = dict(margin=e0["margin"], p=e0["p_contact"], q05=e0["q05"],
                              margin_bias=e1["margin"], p_bias=e1["p_contact"], q05_bias=e1["q05"],
                              max_shift=float(np.max(np.abs(e1["shift"]))))
        bounds = {}
        for name, meas, Ca in (("cur (unbiased log)", cur, Ca0), ("cur (uncalibrated log)", cur, Cab),
                               ("hist (uncalibrated log)", hist, Cab), ("fus (uncalibrated log)", fus, Cab)):
            bounds[name] = ins.prescient(lm, K, cs, T0, Sn, Ca, meas)
        res["plans"][plan_name] = dict(policies=rows, prescient=bounds, nw=nw, n_items=len(cs), t_design=t_design)
    res["cpu"] = time.time() - t_start
    with open(Path(out) / f"info_{scene_name(vessel, D_L, Uc_U, width_B)}.json", "w") as f:
        json.dump(res, f, indent=1)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/v2_local/info")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--scenes", default=None, help="e.g. 3:0.8,kvlcc2:2:0.4")
    ap.add_argument("--set", default=None, choices=("bench", "envelope"), help="named scene set")
    ap.add_argument("--light", action="store_true", help="only the designs the paper uses (server)")
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    scenes = parse_scenes(a.set or a.scenes)
    done = {p.name for p in Path(a.out).glob("info_*.json")}
    jobs = [(v, d, u, w, a.out, a.light) for v, d, u, w in scenes if f"info_{scene_name(v, d, u, w)}.json" not in done]
    if a.workers > 1:
        from multiprocessing import Pool
        with Pool(a.workers) as p:
            for r in p.imap_unordered(analyse_scene, jobs):
                print(f"done {scene_name(**r['scene'])} in {r['cpu']:.0f} s", flush=True)
    else:
        for j in jobs:
            r = analyse_scene(j)
            print(f"done {scene_name(**r['scene'])} in {r['cpu']:.0f} s", flush=True)


if __name__ == "__main__":
    main()
